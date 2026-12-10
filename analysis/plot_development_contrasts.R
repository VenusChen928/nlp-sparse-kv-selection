# Usage: Rscript plot_development_contrasts.R paired.csv primary-contrasts.png
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 2)
results <- read.csv(args[1])
p <- subset(results, purpose == "primary")
labels <- c("Correct vs Blind", "Correct vs Mismatched", "Dynamic vs Frozen",
            "Page 8 vs Page 16", "Gold vs Random")
tasks <- c("multikey_2", "multikey_2", "multivalue", "multikey_3", "multikey_3")
stopifnot(identical(as.character(p$left), c("snap_correct","snap_correct","quest8","quest8","snap_gold")),
          identical(as.character(p$right), c("snap_blind","snap_mismatched","quest_frozen","quest16","snap_random")),
          identical(as.character(p$task), paste0("niah_", tasks)), all(p$n == 50))
png(args[2], width = 1450, height = 720, res = 144, type = "cairo", bg = "white")
par(mar = c(3.5, 0.8, 3.5, 1.2), family = "sans", yaxs = "i", xaxs = "i")
y <- rev(seq_len(nrow(p)))
plot.new()
plot.window(xlim = c(-51, 94), ylim = c(0.35, 5.9))
for (tick in seq(0, 80, 20))
    segments(tick, 0.65, tick, 5.50, col = if (tick == 0) "#73848A" else "#E0E7E8")
text(-50, 5.7, "Paired comparison", adj = 0, font = 2, cex = .82)
text(93, 5.7, "Difference [95% CI]", adj = 1, font = 2, cex = .82)
for (i in seq_len(nrow(p))) {
    text(-50, y[i]+.09, labels[i], adj = 0, cex = .96)
    text(-50, y[i]-.18, tasks[i], adj = 0, cex = .77, col = "#54666C")
    segments(p$ci95_low[i], y[i], p$ci95_high[i], y[i], col = "#196A72", lwd = 3)
    points(p$delta_points[i], y[i], pch = 21, bg = "#124E59", col = "white", lwd = 1.3, cex = 1.45)
    text(93, y[i], sprintf("+%g [%g, %g]", p$delta_points[i], p$ci95_low[i], p$ci95_high[i]),
         adj = 1, cex = .88)
}
axis(1, at = seq(0, 80, 20), pos = .6, cex.axis = .85, tck = -.012, lwd = 0, lwd.ticks = 1)
mtext("Difference in official RULER score (left minus right, points)", side = 1, line = 1.7, cex = .88)
title(main = "Five primary contrasts on the 128K development set", adj = 0, line = 1, cex.main = 1.15)
invisible(dev.off())
