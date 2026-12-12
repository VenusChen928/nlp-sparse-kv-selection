# Render verified report tables and scientific figures with base R (CPU only).
invisible(Sys.setlocale("LC_CTYPE","C.UTF-8"))
options(encoding="UTF-8")
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==1)
out <- normalizePath(args[1])
read <- function(f, ...) read.csv(file.path(out,f),check.names=FALSE,stringsAsFactors=FALSE,...)
ledger <- read("numbers.csv")
plots <- read("data/figure-data.csv")
bind <- read("data/table-bindings.csv")
sheets <- read("data/tables.csv")
stopifnot(!anyDuplicated(ledger$id))
check <- function(id,val) stopifnot(isTRUE(all.equal(as.numeric(val),ledger$value[match(id,ledger$id)],tolerance=1e-13)))
check(plots$id,plots$value)
library(grid)
ink <- "#152D37"; muted <- "#4D636B"; rule <- "#DBE4E6"; teal <- "#006D77"
colors <- c("#126874","#C96831","#5463A1","#9D514C","#558C76","#A38236")
soft <- c("#B44B3F","#DE9751","#577993","#7A728D")
dir.create(file.path(out,"figures"),showWarnings=FALSE)
dir.create(file.path(out,"tables"),showWarnings=FALSE)
dir.create(file.path(out,"cases"),showWarnings=FALSE)
txt <- function(x,y,s,size=10,col=ink,just="left",bold=FALSE,...) {
  grid.text(s,x,y,just=just,gp=gpar(fontsize=size,col=col,fontface=if(bold) "bold" else "plain",lineheight=1.08),...)
}
line <- function(x0,y0,x1,y1,col=rule,w=1,lty=1) grid.segments(x0,y0,x1,y1,gp=gpar(col=col,lwd=w,lty=lty))
box <- function(x,y,w,h,color) grid.rect(x,y,w,h,just=c("left","bottom"),gp=gpar(col=NA,fill=color))
begin <- function(x,y,w,h) pushViewport(viewport(x,y,width=w,height=h,just=c("left","bottom")))
end <- popViewport
save2 <- function(file,w,h,fn) {
  cairo_pdf(file.path(out,paste0(file,".pdf")),width=w,height=h,family="sans",bg="white")
  tryCatch(fn(),finally=dev.off())
  png(file.path(out,paste0(file,".png")),width=w,height=h,units="in",res=170,type="cairo",bg="white",family="sans")
  tryCatch(fn(),finally=dev.off())
}
headpg <- function(title,sub) { txt(.035,.953,title,19,bold=TRUE); txt(.035,.899,sub,10,muted);line(.035,.862,.965,.862) }
legendrow <- function(labels,cols,x=.01,y=.86,w=.98,size=9) {
  widths <- nchar(labels)+6
  starts <- x+w*c(0,head(cumsum(widths),-1))/sum(widths)
  for(j in seq_along(labels)) {
    grid.points(starts[j]+.007,y,pch=15,size=unit(2.3,"mm"),gp=gpar(col=cols[j]))
    txt(starts[j]+.021,y,labels[j],size)
  }
}
num <- function(x) ifelse(abs(x-round(x))<1e-6,as.character(round(x)),sub("0$","",sprintf("%.2f",x)))
subsetp <- function(f,p) plots[plots$asset==f & plots$panel==p,,drop=FALSE]
mat <- function(d) {
  rr <- unique(d$category); cc <- unique(d$series)
  m <- matrix(NA,length(rr),length(cc),dimnames=list(rr,cc))
  m[cbind(match(d$category,rr),match(d$series,cc))] <- d$value
  stopifnot(!anyNA(m))
  m
}
bars <- function(d,title,limit=100,cols=colors,left=.25,scaled=FALSE,showlegend=TRUE) {
  m <- mat(d); nr <- nrow(m); nc <- ncol(m)
  txt(.01,.965,title,13,bold=TRUE)
  if(showlegend) legendrow(colnames(m),cols,y=.85)
  top <- if(showlegend) .74 else .84
  bottom <- .13; right <- .915; dx <- (right-left)/limit
  ticks <- if(limit==100) c(0,25,50,75,100) else pretty(c(0,limit),4)
  ticks <- ticks[ticks>=0 & ticks<=limit]
  for(v in ticks) { x<-left+dx*v;line(x,bottom,x,top);txt(x,.065,num(v),8,muted,"center") }
  slot<-(top-bottom)/nr
  for(i in seq_len(nr)) {
    cy<-top-(i-.5)*slot
    txt(left-.015,cy,rownames(m)[i],9,just="right")
    for(j in seq_len(nc)) {
      bh<-slot*.72/nc; yy<-cy+(nc/2-j)*bh
      box(left,yy,dx*m[i,j],bh*.78,cols[j])
      txt(left+dx*m[i,j]+.008,yy+bh*.39,if(scaled) sprintf("%.2f",m[i,j]) else num(m[i,j]),8)
    }
  }
}
stacked <- function(d,title,left=.28) {
  m<-mat(d); maxv<-max(rowSums(m)); lim<-max(10,ceiling(maxv/10)*10)
  txt(.01,.965,title,13,bold=TRUE)
  legendrow(colnames(m),soft,y=.835,size=8)
  lo<-.13; hi<-.70; right<-.925; slot<-(hi-lo)/nrow(m)
  for(v in pretty(c(0,lim),4)) if(v>=0 && v<=lim) {
    x<-left+(right-left)*v/lim; line(x,lo,x,hi);txt(x,.065,as.character(v),8,muted,"center")
  }
  for(i in seq_len(nrow(m))) {
    y<-hi-(i-.5)*slot;txt(left-.012,y,rownames(m)[i],9,just="right")
    pos<-0
    for(j in seq_len(ncol(m))) {
      v<-m[i,j];x<-left+(right-left)*pos/lim;w<-(right-left)*v/lim
      box(x,y-slot*.30,w,slot*.60,soft[j])
      if(v>0 && w>.038) txt(x+w/2,y,as.character(v),8,"white","center",TRUE)
      pos<-pos+v
    }
    txt(left+(right-left)*pos/lim+.012,y,as.character(pos),9,bold=TRUE)
  }
}
panel <- function(x,y,w,h,fn) { begin(x,y,w,h);fn();end() }
shortmethod<-function(s) sub("StreamingLLM postprefill","StreamingLLM",s,fixed=TRUE)

save2("figures/F1-native",13,6.9,function(){
 headpg("Native RULER performance across context lengths","F1   /   Native access   /   RULER_50 development   /   13 tasks × 50 items per length and method")
 panel(.035,.11,.45,.70,function(){
   d<-subsetp("F1","Length profile"); m<-mat(d)
   txt(.01,.966,"Macro-average official score",13,bold=TRUE)
   legendrow(shortmethod(colnames(m))[1:3],colors[1:3],y=.855)
   legendrow(shortmethod(colnames(m))[4:6],colors[4:6],y=.785)
   x<-seq(.09,.96,length.out=nrow(m)); lo<-.125;hi<-.69
   for(v in seq(0,100,25)){y<-lo+(hi-lo)*v/100;line(x[1],y,tail(x,1),y);txt(.065,y,v,8,muted,"right")}
   for(j in seq_len(ncol(m))) {
     y<-lo+(hi-lo)*m[,j]/100
     grid.lines(x,y,gp=gpar(col=colors[j],lwd=2.4,lty=c(1,2,3,1,1,2)[j]))
     grid.points(x,y,pch=c(16,15,17,18,16,15)[j],size=unit(2,"mm"),gp=gpar(col=colors[j]))
   }
   for(i in seq_along(x)) txt(x[i],.06,rownames(m)[i],9,muted,"center")
 })
 panel(.53,.10,.435,.73,function(){
   d<-subsetp("F1","128K task grid");m<-mat(d)
   txt(0,.957,"128K official score by task",13,bold=TRUE)
   labels<-c("Full","Drop","Stream","Snap","Q-p8","Q-p16")
   x0<-.245;ww<-(1-x0)/ncol(m);hh<-.79/nrow(m)
   pal<-colorRampPalette(c("#F2F6F6","#9CCAC6","#006773","#153D4F"))(101)
   for(j in seq_len(ncol(m)))txt(x0+(j-.5)*ww,.865,labels[j],8,just="center",bold=TRUE)
   for(i in seq_len(nrow(m))){
     yy<-.825-i*hh;txt(x0-.012,yy+hh/2,rownames(m)[i],8,just="right")
     for(j in seq_len(ncol(m))){
       v<-m[i,j]; xx<-x0+(j-1)*ww;box(xx,yy,ww*.985,hh*.965,pal[1+round(v)])
       txt(xx+ww/2,yy+hh/2,num(v),8,if(v>=55)"white" else ink,"center")
     }
   }
 })
 txt(.035,.047,"Each task has equal weight in the macro average. Heatmap cells use the official 0–100 score.",9,muted)
})
save2("figures/F2-question",12.2,7.4,function(){
 headpg("Question conditioning in SnapKV","F2   /   128K matched replay   /   Dev = RULER_50, n = 50   /   Conf = fixed-position confirmation, n = 150")
 panel(.035,.48,.46,.34,function() bars(subsetp("F2","Multikey-2 score"),"Multikey-2  /  official score",left=.25))
 panel(.54,.48,.425,.34,function() bars(subsetp("F2","Transfer and contrast"),"Development contrasts  /  official score",left=.20))
 panel(.035,.075,.93,.37,function() stacked(subsetp("F2","Error composition"),"Multikey-2 error counts by outcome",left=.18))
 txt(.035,.035,"Assigned donor = value belonging to the key used for Mismatched. The other arms use the same donor label for classification.",9,muted)
})
save2("figures/F3-refresh",13,7.2,function(){
 headpg("Selecting context once or at every answer step","F3   /   128K matched replay   /   Development n = 50, except multivalue Quest Frozen and Dynamic from confirmation n = 150")
 panel(.035,.12,.50,.69,function() bars(subsetp("F3","Selection frequency"),"Official score",left=.22))
 panel(.56,.47,.40,.34,function() bars(subsetp("F3","single-3 visibility"),"Single-3  /  complete value coverage (%)",limit=10,left=.31,scaled=TRUE))
 panel(.56,.09,.40,.34,function() bars(subsetp("F3","multivalue visibility"),"Multivalue  /  complete value coverage (%)",left=.31,scaled=TRUE))
 txt(.035,.04,"Visibility averages sparse layer/head pairs, then targets and items. Across-step means weight each item equally. Snap multivalue uses development.",9,muted)
})
save2("figures/F4-granularity",12.5,5.6,function(){
 headpg("Quest page size under extrema scoring","F4   /   128K matched replay   /   Dev = RULER_50, n = 50   /   Conf = fixed-position confirmation, n = 150")
 panel(.035,.13,.45,.66,function() bars(subsetp("F4","Official score"),"Official score",left=.30))
 panel(.53,.13,.435,.66,function() bars(subsetp("F4","Distractor exposure"),"Distractor exposure (%)",left=.31,scaled=TRUE))
 txt(.035,.05,"Exposure = fraction of visible prompt slots occupied by annotated distractors. Average across decode steps within each item, then across items.",9,muted)
})
save2("figures/F5-restoration",12.5,7.3,function(){
 headpg("Gold evidence and the surrounding context","F5   /   RULER_50 development   /   128K matched replay   /   n = 50 per arm and task   /   Post hoc")
 panel(.035,.475,.93,.345,function() bars(subsetp("F5","Official score"),"Official score",left=.15))
 panel(.035,.085,.455,.345,function() stacked(subsetp("F5","qa_1 errors"),"QA-1  /  error counts",left=.34))
 panel(.525,.085,.44,.345,function() stacked(subsetp("F5","multikey-3 errors"),"Multikey-3  /  error counts",left=.34))
 txt(.035,.035,"Corrected Snap + Gold evicts the lowest eligible ranks. Gold is the QA-1 document or the full multikey-3 needle. Only Gold + Random and Gold only force the full prefix.",9,muted)
})
save2("cases/case-A-steps",9.7,4.8,function(){
  d<-subsetp("case-A-steps","Complete target")
  p<-read("data/case-A.csv")[1,"Subset pos."]
  headpg("Complete target visibility during the answer",paste0("Case A   /   Single-3   /   Development   /   128K matched replay   /   n = 1   /   Subset position ",p))
  panel(.055,.13,.89,.66,function(){
    arms<-unique(d$series);legendrow(arms,colors,y=.98)
    ma<-max(as.numeric(d$category)); yl<-ceiling(max(d$value)/5)*5
    if(yl==0)yl<-1
    for(v in pretty(c(0,yl),4)) if(v>=0 && v<=yl){y<-.16+.65*v/yl;line(.1,y,.98,y);txt(.085,y,paste0(num(v),"%"),8,muted,"right")}
    for(v in pretty(c(0,ma),6)) if(v>=0 && v<=ma){x<-.1+.88*v/ma;txt(x,.075,v,8,muted,"center")}
    for(j in seq_along(arms)){
      g<-d[d$series==arms[j],]; x<-.1+.88*as.numeric(g$category)/ma; y<-.16+.65*g$value/yl
      grid.lines(x,y,gp=gpar(col=colors[j],lwd=2,lty=c(1,2,1)[j]))
    }
  })
  txt(.5,.065,"Decode step (first replay = 0)",10,muted,"center")
})

wrapcell <- function(s,n) {
  if(is.na(s) || !nzchar(as.character(s))) return("")
  paras<-strsplit(as.character(s),"\n",fixed=TRUE)[[1]]
  paste(unlist(lapply(paras,function(p){
    if(!nzchar(p)) return("")
    w<-unlist(strsplit(p,"[[:space:]]+"))
    bits<-unlist(lapply(w,function(z) if(nchar(z)>n) substring(z,seq(1,nchar(z),n),pmin(seq(1,nchar(z),n)+n-1,nchar(z))) else z))
    ans<-character(); current<-""
    for(z in bits){if(nchar(current)+nchar(z)+1>n && nzchar(current)){ans<-c(ans,current);current<-""}
                    current<-if(nzchar(current)) paste(current,z) else z}
    c(ans,current)
  })),collapse="\n")
}
cellnum <- function(x,k) {
  if(is.na(x)) return("")
  if(grepl(" p$|^p$|^Exact p$",k) && x>0 && x<.001) return(sprintf("%.2e",x))
  if(x==round(x)) return(sprintf("%.0f",x))
  if(grepl(" p$|^p$",k)) return(sub("0+$","",sprintf("%.4f",x)))
  sub("\\.$","",sub("0+$","",sprintf(if(grepl("GiB|MiB|%",k)) "%.3f" else "%.2f",x)))
}
for(i in seq_len(nrow(sheets))){
  rec<-sheets[i,]; asset<-rec$asset
  data<-read(paste0("data/",asset,".csv"),colClasses="character",na.strings=character())
  numeric_cells<-bind[bind$asset==asset,]
  # Read the exported cells back before applying display rounding.
  for(j in seq_len(nrow(numeric_cells))){
    v<-numeric_cells[j,]; x<-as.numeric(data[v$row,v$column]); check(v$id,x)
    data[v$row,v$column]<-cellnum(x,v$column)
  }
  nc<-ncol(data); nr<-nrow(data); headers<-names(data)
  isnum<-headers %in% unique(numeric_cells$column)
  charwidth<-vapply(seq_len(nc),function(j){
    caps<-if(isnum[j]) 11 else if(headers[j]=="Decoded output") 71 else if(grepl("Finding|Evidence$|ive in order|Unavailable",headers[j])) 53 else 33
    max(if(isnum[j]) 5 else 8,min(caps,max(nchar(c(headers[j],data[[j]])))))
  },numeric(1))
  if(asset=="T2-skeleton")charwidth<-c(30,48,48)
  if(asset=="T-primary")charwidth<-c(23,13,rep(c(5,7,7,7,10,10,4,4,4),2))
  total<-sum(charwidth+2)
  inch<-max(8.4,min(19,total*.070+1))
  fs<-min(10,max(8.3,(inch-0.8)*72/total*1.65))
  wr<-lapply(seq_len(nc),function(j) vapply(data[[j]],wrapcell,character(1),n=charwidth[j]))
  wh<-mapply(wrapcell,headers,charwidth,USE.NAMES=FALSE)
  nlines<-function(s) 1+lengths(regmatches(s,gregexpr("\n",s,fixed=TRUE)))
  hline<-fs*1.30/72
  hrow<-pmax(if(asset=="T2-skeleton") .55 else .235,
            apply(do.call(cbind,lapply(wr,nlines)),1,max)*hline+.106)
  hhead<-max(nlines(wh))*hline+.16
  subtitle<-wrapcell(rec$subtitle,max(67,floor(inch*12)))
  foot<-wrapcell(rec$note,max(55,floor(inch*13)))
  top<-0.69+(max(nlines(subtitle),1)-1)*.16
  h<-top+hhead+sum(hrow)+.22+if(nzchar(foot)) nlines(foot)*.16+.1 else .10
  dest<-if(startsWith(asset,"case-")) "cases" else "tables"
  save2(paste0(dest,"/",asset),inch,h,function(){
    # Inches keep line heights stable across wide primary tables and long appendices.
    gi<-function(x)unit(x,"inches")
    tt<-function(x,y,s,size=fs,col=ink,bold=FALSE,align="left"){
      grid.text(s,gi(x),gi(y),just=c(align,"center"),gp=gpar(fontfamily="sans",fontsize=size,col=col,
               fontface=if(bold)"bold" else "plain",lineheight=1.04))
    }
    recti<-function(x,y,w,hei,fill)grid.rect(gi(x),gi(y),gi(w),gi(hei),just=c("left","bottom"),gp=gpar(fill=fill,col=NA))
    tt(.31,h-.24,rec$title,16,bold=TRUE)
    tt(.31,h-.49-(nlines(subtitle)-1)*.06,subtitle,9,col=muted)
    widths<-(inch-.60)*(charwidth+2)/total
    xs<-.30+c(0,head(cumsum(widths),-1))
    y<-h-top;recti(.30,y-hhead,inch-.60,hhead,"#E0EFEE")
    for(j in seq_len(nc)) tt(xs[j]+.045,y-hhead/2,wh[j],fs-.25,bold=TRUE)
    y<-y-hhead
    for(r in seq_len(nr)){
      highlight<-asset=="T1-resources" && data[r,1] %in% c("SnapKV","Quest p8","Quest p16") && data[r,2]=="native"
      if(highlight || r%%2==0)recti(.30,y-hrow[r],inch-.60,hrow[r],if(highlight)"#E3EFEE" else "#F3F6F7")
      for(j in seq_len(nc)) tt(xs[j]+.045,y-hrow[r]/2,wr[[j]][r],bold=highlight && j %in% c(1,3,6))
      y<-y-hrow[r]
    }
    recti(.30,y-.01,inch-.60,.01,rule)
    if(nzchar(foot))tt(.31,y-.12-nlines(foot)*.064,foot,8.4,col=muted)
  })
}
reference <- read("data/reference-values.csv")
check(reference$id,reference$value)
stopifnot(setequal(ledger$id,c(plots$id,bind$id,reference$id)))
assets<-c(file.path("figures",c("F1-native","F2-question","F3-refresh","F4-granularity","F5-restoration")),
          "cases/case-A-steps",file.path(ifelse(startsWith(sheets$asset,"case-"),"cases","tables"),sheets$asset))
for(ext in c(".pdf",".png")) stopifnot(all(file.size(file.path(out,paste0(assets,ext)))>1000))
cat("Rendered and checked", length(unique(plots$asset)), "figure/trace pairs and",nrow(sheets),"table pairs.\n")
