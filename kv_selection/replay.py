"""E0 single-item, original-position Qwen3 replay in the pinned environment."""

from contextlib import contextmanager
import hashlib
import time
import types

import numpy as np
import torch
from transformers import DynamicCache
from transformers.models.qwen3.modeling_qwen3 import apply_rotary_pos_emb
from quest.common.metadata import (QuestMetadata, gather_gqa_kv, grouped_quest_page_scores,
                                   selected_token_indices, select_quest_pages)
from snapkv.common.policy import snapkv_attention_votes, pooled_votes, select_snapkv_indices
from snapkv.common.qwen3_snapkv import _repeat_kv
from .visibility import span_visibility
from .evidence import ids_hash


@contextmanager
def attention(model, callback):
    originals = []
    try:
        for layer in model.model.layers:
            module = layer.self_attn
            original = module.forward
            originals.append((module, original))
            def wrapped(self, *args, _original=original, **kwargs):
                return callback(self, _original, *args, **kwargs)
            module.forward = types.MethodType(wrapped, module)
        yield
    finally:
        for module, original in originals:
            module.forward = original


def project(module, hidden_states, position_embeddings):
    shape = (*hidden_states.shape[:2], -1, module.head_dim)
    q = module.q_norm(module.q_proj(hidden_states).view(shape)).transpose(1,2)
    k = module.k_norm(module.k_proj(hidden_states).view(shape)).transpose(1,2)
    q, k = apply_rotary_pos_emb(q, k, *position_embeddings)
    v = module.v_proj(hidden_states).view(shape).transpose(1,2)
    return q, k, v


def snap_choices(module, hidden, embeddings, keys, cut, n, cfg):
    w = cfg["snap_window"]
    q, _, _ = project(module, hidden[:, -w:], tuple(x[:, -w:] for x in embeddings))
    keys = _repeat_kv(keys, module.num_key_value_groups)
    # Native voting only reads the last W queries, but validates equal Q/K shapes.
    query = torch.empty_like(keys)
    query[..., -w:, :] = q
    votes = snapkv_attention_votes(query, keys, w)
    scores = pooled_votes(votes, cfg["snap_kernel"], cfg["snap_pool"])
    voted = select_snapkv_indices(scores[..., :cut], cfg["snap_voted"])
    tail = torch.arange(n-cfg["snap_protected"], n, device=q.device).expand(1, q.shape[1], -1)
    if voted.shape[-1] != 1888 or tail.shape[-1] != 32 or cut > n-32:
        raise ValueError("SnapKV requires 1,888 voted and 32 disjoint protected IDs")
    return torch.cat([voted, tail], -1)


def exchange(selection, item, arm, seed, allow_partial=False, *, historical=False):
    """Exchange positions in pooled-vote rank order with matched donor counts."""
    changed = exchange_positions(selection.cpu().numpy(), item, arm, seed, allow_partial, historical=historical)
    return torch.as_tensor(changed, device=selection.device)


def exchange_positions(selection, item, arm, seed, allow_partial=False, *, historical=False):
    spans = [(s["start"],s["end"]) for s in item.spans if s["role"] == "target"
             or (arm.startswith("needle") and s["role"] == "target_key")]
    gold = np.unique(np.concatenate([np.arange(a,b) for a,b in spans]))
    base = selection.copy()
    rng = np.random.default_rng(seed)
    for head in base[0]:
        missing = np.setdiff1d(gold, head)
        # A fixed seed per layer gives the same random ordering in both arms.
        is_gold = np.isin(head, gold)
        slots = np.flatnonzero((head < item.cut) & ~is_gold)
        if not historical and not arm.startswith("needle"):
            # Native top-k returns descending scores. Ties follow the returned slot order.
            slots = slots[::-1]
        if arm.startswith("needle"):
            # The E0 sanity control retains its registered paired construction.
            missing = gold
            slots = np.concatenate((np.flatnonzero(is_gold), slots))
        k = len(missing)
        if allow_partial:
            # Protected positions stay fixed. Restore missing eligible document tokens
            # in original prompt order up to the number of removable non-gold slots.
            missing = missing[missing < item.cut][:len(slots)]
            k = len(missing)
        elif len(slots) < k or (gold >= item.cut).any():
            raise ValueError("infeasible smoke replacement")
        if k:
            # Choose only unseen non-gold prompt positions. Rejection samples
            # without constructing a full permutation of the long context.
            unavailable = set(head) | set(gold)
            donors = []
            while len(donors) < k:
                candidate = int(rng.integers(item.cut))
                if candidate not in unavailable:
                    donors.append(candidate)
                    unavailable.add(candidate)
            head[slots[:k]] = donors if arm in ("snap_random","needle_removed") else missing
    return base


def mask_or_gather(q, keys, values, pos, backend, module):
    if backend == "mask":
        keys = _repeat_kv(keys, module.num_key_value_groups)
        values = _repeat_kv(values, module.num_key_value_groups)
        scores = q @ keys.transpose(-2,-1) * module.scaling
        keep = torch.zeros_like(scores, dtype=torch.bool)
        keep.scatter_(-1, pos.unsqueeze(2), True)
        scores.masked_fill_(~keep, -torch.inf)
    else:
        keys = gather_gqa_kv(keys, pos)
        values = gather_gqa_kv(values, pos)
        scores = q @ keys.transpose(-2,-1) * module.scaling
    return torch.softmax(scores, dim=-1, dtype=torch.float32).to(q.dtype) @ values


class Replay:
    def __init__(self, model, item, arm, cfg, reference=None):
        self.model, self.item, self.arm, self.cfg = model, item, arm, cfg
        self.n = len(item.ids)
        self.quest = arm.startswith("quest")
        self.snap = arm.startswith(("snap","needle"))
        self.physical = arm == "snap_physical"
        self.page = 16 if arm == "quest16" else cfg["quest_default_page"]
        self.tail = ((self.n-1)//16)*16
        self.selected, self.metadata, self.first = {}, {}, {}
        self.pages, self.position_sets = {}, {}
        self.reference = reference
        self.step = 0
        self.shared_prefix = True
        self.distractor_tokens = None
        self.previous_pages = None

    def prefill(self, module, original, hidden_states, position_embeddings, **kwargs):
        out = original(hidden_states=hidden_states, position_embeddings=position_embeddings, **kwargs)
        i = module.layer_idx
        keys = kwargs["past_key_values"].layers[i].keys
        choices = snap_choices(module, hidden_states, position_embeddings, keys,
                               self.item.cut, self.n, self.cfg)
        self.selected[i] = self.transform_selection(choices, i)
        return out

    def transform_selection(self, choices, i):
        if self.arm in ("snap_gold","snap_random","needle_present","needle_removed"):
            choices = exchange(choices, self.item, self.arm, self.cfg["seed"]+i,
                               allow_partial=self.cfg.get("restoration_policy") == "eligible_document_prefix")
        return choices

    def select_pages(self, i, query, keys):
        if i not in self.metadata:
            # Historical candidates are complete pages before the fixed tail.
            self.metadata[i] = QuestMetadata.from_keys(keys[..., :self.tail, :], self.page)
        if self.arm in ("quest_mask", "quest_gather") and self.shared_prefix:
            pages = self.reference["pages"][self.step][i]
        elif self.arm == "quest_frozen" and self.step:
            pages = self.first[i]
        else:
            scores = grouped_quest_page_scores(query, self.metadata[i])
            quota = self.cfg["prompt_limit"] - (self.n-self.tail)
            pages = select_quest_pages(scores, (quota//16)*16//self.page,
                                       min_pages=1, always_keep_last_page=False)
        if self.step == 0:
            self.first[i] = pages
        self.pages[i] = pages
        pos, _ = selected_token_indices(pages, self.page, self.tail)
        tail = torch.arange(self.tail, self.n, device=keys.device).expand(1,query.shape[1],-1)
        return torch.cat((pos,tail), -1)

    def decode(self, module, original, hidden_states, position_embeddings, **kwargs):
        i = module.layer_idx
        if self.quest and i in self.cfg["quest_dense_layers"]:
            return original(hidden_states=hidden_states, position_embeddings=position_embeddings, **kwargs)
        q,k,v = project(module, hidden_states, position_embeddings)
        if self.physical:
            k, v = (_repeat_kv(x, module.num_key_value_groups) for x in (k,v))
        keys, values = kwargs["past_key_values"].update(k,v,i,{"cache_position":kwargs["cache_position"]})
        pos = self.select_pages(i,q,keys) if self.quest else self.selected[i]
        self.position_sets[i] = pos
        if self.physical:
            if keys.shape[-2] != pos.shape[-1] + self.step:
                raise ValueError("physical cache occupancy mismatch")
            scores = q @ keys.transpose(-2,-1) * module.scaling
            out = torch.softmax(scores, dim=-1, dtype=torch.float32).to(q.dtype) @ values
        else:
            if keys.shape[-2] != self.n+self.step:
                raise ValueError("logical cache occupancy mismatch")
            generated = torch.arange(self.n, self.n+self.step, device=q.device).expand(1,q.shape[1],-1)
            pos = torch.cat((pos,generated),-1)
            backend = "mask"
            if self.arm == "quest_gather" or (self.quest and self.cfg.get("sparse_backend") != "mask" and self.arm != "quest_mask"):
                backend = "gather"
            out = mask_or_gather(q,keys,values,pos,backend,module)
        return module.o_proj(out.transpose(1,2).reshape(*hidden_states.shape[:2],-1)), None

    def observe(self, compute):
        if not self.position_sets:
            return {"dense_count": self.n+self.step, "dense_layers":len(self.model.model.layers)}
        ordered = torch.stack([self.position_sets[i][0] for i in sorted(self.position_sets)])
        width = ordered.shape[-1]
        if width > self.cfg["prompt_limit"] or width+self.step > self.cfg["budget"]:
            raise ValueError("visible count exceeds quota")
        record = dict(prompt_per_layer_head=width, generated_per_layer_head=self.step,
                      total_per_layer_head=width+self.step, underfill=self.cfg["prompt_limit"]-width,
                      sparse_layers=ordered.shape[0], query_heads=ordered.shape[1],
                      dense_per_layer_head=self.n+self.step if self.quest else 0)
        if compute:
            positions = ordered.cpu().numpy()
            if positions.min() < 0 or positions.max() >= self.n:
                raise ValueError("invalid original prompt position")
            spans = [(s["start"],s["end"]) for s in self.item.spans if s["role"] == "target"]
            stats = span_visibility(positions, spans)
            if self.distractor_tokens is None:
                self.distractor_tokens = np.zeros(self.n, dtype=bool)
                for span in self.item.spans:
                    if span["role"].startswith("distractor"):
                        self.distractor_tokens[span["start"]:span["end"]] = True
                for start, stop in spans:
                    self.distractor_tokens[start:stop] = False
            stats["distractor_fraction_of_visible_prompt"] = float(
                self.distractor_tokens[positions].mean()
            )
            donor = self.item.audit.get("donor_key")
            if donor is not None and self.snap:
                spans_for_donor = [(s["start"],s["end"]) for s in self.item.spans
                                   if s["role"]=="distractor_value" and s["group"]==donor]
                donor_stats = span_visibility(positions,spans_for_donor)
                stats["donor_full"] = donor_stats["full"]
                stats["donor_mean_token"] = donor_stats["mean_token"]
            if self.item.row["task"] in ("niah_multivalue","qa_1") and self.quest:
                current = torch.stack([self.pages[i][0] for i in sorted(self.pages)]).sort(dim=-1).values
                if self.previous_pages is not None:
                    where = torch.searchsorted(self.previous_pages,current).clamp_max(current.shape[-1]-1)
                    record["previous_page_overlap"] = float((self.previous_pages.gather(-1,where)==current).float().mean())
                self.previous_pages = current
            if len(spans)>10:
                stats.pop("per_span_full")
            record["visibility"] = stats
            record["selection_sha256"] = hashlib.sha256(positions.astype("<i4").tobytes()).hexdigest()
        return record

    @torch.inference_mode()
    def run(self, tokenizer, cap):
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()
        start = time.monotonic()
        item = self.item
        model = self.model
        true_ids = torch.tensor([item.ids],device=model.device)
        actual_hash = ids_hash(true_ids[0].cpu().tolist())
        if actual_hash != item.audit["generation_prompt_sha256"]:
            raise ValueError("generation prompt differs from true prompt")
        cache = DynamicCache(config=model.config)
        def forward(tokens, **kwargs):
            return model(input_ids=tokens,past_key_values=cache,use_cache=True,logits_to_keep=1,
                         **kwargs).logits[0,-1].float()
        forward(true_ids[:,:item.cut])
        if self.snap:
            branch = {"snap_blind":"blind", "snap_mismatched":"mismatched"}.get(self.arm,"correct")
            with attention(model, self.prefill):
                dense = forward(torch.tensor([item.branches[branch]], device=model.device))
            if branch != "correct":
                cache.crop(item.cut)
                dense = forward(true_ids[:,item.cut:])
        else:
            dense = forward(true_ids[:,item.cut:])
        if self.arm != "dense_reference":
            cache.crop(self.n-1)
            if self.physical:
                for i, layer in enumerate(cache.layers):
                    pos = self.selected[i][...,:-1]
                    layer.keys = gather_gqa_kv(layer.keys,pos)
                    layer.values = gather_gqa_kv(layer.values,pos)
        eos = model.generation_config.eos_token_id
        stops = set(eos if isinstance(eos,list) else [eos])
        tokens, logits, pages, steps, deltas = [], [], [], [], []
        next_id = true_ids[:,-1:]
        from contextlib import nullcontext
        ctx = attention(model,self.decode) if self.snap or self.quest else nullcontext()
        with ctx:
            for step in range(cap):
                self.step = step
                if self.arm == "dense_reference" and step == 0:
                    scores = dense
                else:
                    origin = self.n-1+step
                    physical_offset = self.cfg["prompt_limit"]-1+step if self.physical else origin
                    scores = forward(next_id, position_ids=torch.tensor([[origin]],device=model.device),
                                     cache_position=torch.tensor([physical_offset],device=model.device))
                token = int(scores.argmax())
                if self.reference and self.shared_prefix:
                    other = self.reference["logits"][step]
                    diff = (scores-other).abs()
                    best = other.topk(2).values
                    deltas.append(dict(step=step,max=float(diff.max()),mean=float(diff.mean()),
                                       ref_margin=float(best[0]-best[1]),same_argmax=token==self.reference["tokens"][step]))
                    self.shared_prefix = token == self.reference["tokens"][step]
                tokens.append(token)
                diagnostic = self.cfg.get("experiment") in ("E0 smoke","E0 qualification")
                if diagnostic and self.arm in ("quest8","snap_correct","dense_reference"):
                    logits.append(scores.detach())
                if diagnostic and self.arm == "quest8":
                    pages.append(dict(self.pages))
                steps.append(self.observe(step==0 or (self.quest and self.arm != "quest_frozen")))
                if token in stops:
                    break
                next_id = torch.tensor([[token]],device=model.device)
        pred = tokenizer.decode(tokens,skip_special_tokens=True)
        torch.cuda.synchronize()
        record = dict(arm=self.arm,tokens=tokens,pred=pred,steps=steps,deltas=deltas,
                      prompt_sha256=actual_hash,seconds=time.monotonic()-start,
                      allocated_gib=torch.cuda.max_memory_allocated()/2**30,
                      reserved_gib=torch.cuda.max_memory_reserved()/2**30,cap_hit=len(tokens)==cap and tokens[-1] not in stops)
        return record, dict(tokens=tokens,logits=logits,pages=pages)
