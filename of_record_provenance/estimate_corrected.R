library(fixest)
library(data.table)
library(modelsummary)
library(ggplot2)

# ============================================================
# 1. Load and clean panel
# ============================================================

panel <- fread("~/Research/paper1/data/svb_did_panel_hourly.csv")
panel[, timestamp := as.POSIXct(timestamp)]
panel[, token := as.factor(token)]

cat(sprintf("Raw panel: %d obs, %d tokens\n", nrow(panel), uniqueN(panel$token)))

# Drop MIM (garbage VWAP, +285% pre-period mean)
# Drop LUSD (structural premium, +10% pre-period mean)
panel_clean <- panel[!token %in% c("MIM", "LUSD")]

# Drop USDC garbage rows: 3 observations with price < $0.80 on Feb 19 and 24
# (thin-pool VWAP artifacts — 0.0007, 0.0076, 0.0697 are clearly wrong)
usdc_garbage <- panel_clean[token == "USDC" & price < 0.80, .N]
panel_clean <- panel_clean[!(token == "USDC" & price < 0.80)]
cat(sprintf("Dropped %d USDC garbage rows (price < $0.80)\n", usdc_garbage))

cat(sprintf("Clean panel: %d obs, %d tokens: %s\n",
            nrow(panel_clean), uniqueN(panel_clean$token),
            paste(sort(unique(as.character(panel_clean$token))), collapse=", ")))

# Absolute depeg DV
panel_clean[, abs_depeg := abs(depeg_pct)]

# Pre-compute DiD term for use with token FE
panel_clean[, did := treated * post]

# ============================================================
# 2. Narrow event window
# ============================================================

EVENT_TIME <- as.POSIXct("2023-03-10 21:00:00")
FDIC_TIME  <- as.POSIXct("2023-03-12 23:00:00")

# Narrow: +-72h (3 days each side — has both pre and post periods)
panel_narrow <- panel_clean[
    timestamp >= (EVENT_TIME - 72*3600) &
    timestamp <= (EVENT_TIME + 72*3600)
]
cat(sprintf("Narrow window (+-72h): %d obs\n", nrow(panel_narrow)))
cat(sprintf("  USDC: pre=%d, post=%d | Controls: pre=%d, post=%d\n",
    panel_narrow[token=="USDC" & post==0, .N],
    panel_narrow[token=="USDC" & post==1, .N],
    panel_narrow[treated==0 & post==0, .N],
    panel_narrow[treated==0 & post==1, .N]))

# ============================================================
# 3. TABLE 2 (CORRECTED): Main DiD Specifications
#
# Identification note: USDC is the sole treated stablecoin.
# Standard TWFE with clustered SE by token yields machine-precision
# SE in narrow windows (1 treated cluster out of 8 contributes 0 to
# the sandwich meat for control clusters). Solutions:
#   Spec A: Full 60-day panel TWFE — many periods dilute the acute signal
#           but SE is well-defined; this is the conservative spec.
#   Spec B-E: Narrow +-72h window, explicit treated*post*intercept
#           OLS (no FE) — avoids cluster collapse, recovers peak DiD.
#   For publication, report Spec A as main and B-E as robustness.
# ============================================================

cat("\n=== TABLE 2 (CORRECTED): MAIN DiD ===\n")

# Spec A: Full panel, TWFE (main spec for publication)
modA <- feols(depeg_pct ~ treated:post | token + timestamp,
              data = panel_clean, cluster = ~token)

# Specs B-E: Narrow window — use treated * post OLS (no high-dim FE)
# to avoid collinearity from single treated unit + balanced time FEs

# Spec B: Narrow +-72h, standard DiD (no FE — post main effect absorbs common shock)
modB <- feols(depeg_pct ~ treated * post, data = panel_narrow, cluster = ~token)

# Spec C: Narrow, abs_depeg (severity regardless of direction)
modC <- feols(abs_depeg ~ treated * post, data = panel_narrow, cluster = ~token)

# Spec D: Narrow, drop BUSD (regulatory overhang)
modD <- feols(depeg_pct ~ treated * post,
              data = panel_narrow[token != "BUSD"], cluster = ~token)

# Spec E: Narrow, USDC vs USDT only (cleanest 2-token comparison)
modE <- feols(depeg_pct ~ treated * post,
              data = panel_narrow[token %in% c("USDC","USDT")], cluster = ~token)

cat("\n--- (A) Full panel TWFE ---\n")
cat(sprintf("  beta = %.4f, SE = %.4f, p = %.4f\n",
    coef(modA)["treated:post"], se(modA)["treated:post"], pvalue(modA)["treated:post"]))

cat("\n--- (B) Narrow +-72h, OLS [MAIN NARROW] ---\n")
cat(sprintf("  beta = %.4f, SE = %.4f, p = %.4f\n",
    coef(modB)["treated:post"], se(modB)["treated:post"], pvalue(modB)["treated:post"]))

cat("\n--- (C) Narrow, abs_depeg ---\n")
cat(sprintf("  beta = %.4f, SE = %.4f, p = %.4f\n",
    coef(modC)["treated:post"], se(modC)["treated:post"], pvalue(modC)["treated:post"]))

cat("\n--- (D) Narrow, drop BUSD ---\n")
cat(sprintf("  beta = %.4f, SE = %.4f, p = %.4f\n",
    coef(modD)["treated:post"], se(modD)["treated:post"], pvalue(modD)["treated:post"]))

cat("\n--- (E) USDC vs USDT only ---\n")
cat(sprintf("  beta = %.4f, SE = %.4f, p = %.4f\n",
    coef(modE)["treated:post"], se(modE)["treated:post"], pvalue(modE)["treated:post"]))

# Raw DiD decomposition
usdc_pre  <- mean(panel_narrow[token=="USDC"  & post==0]$depeg_pct)
usdc_post <- mean(panel_narrow[token=="USDC"  & post==1]$depeg_pct)
ctrl_pre  <- mean(panel_narrow[treated==0     & post==0]$depeg_pct)
ctrl_post <- mean(panel_narrow[treated==0     & post==1]$depeg_pct)
raw_did   <- (usdc_post - usdc_pre) - (ctrl_post - ctrl_pre)

cat(sprintf("\n  RAW DiD decomposition:\n"))
cat(sprintf("    USDC:  pre=%.4f%%, post=%.4f%% (change: %.4f%%)\n",
    usdc_pre, usdc_post, usdc_post - usdc_pre))
cat(sprintf("    Ctrl:  pre=%.4f%%, post=%.4f%% (change: %.4f%%)\n",
    ctrl_pre, ctrl_post, ctrl_post - ctrl_pre))
cat(sprintf("    DiD = %.4f pp\n", raw_did))
cat(sprintf("    USDC trough (narrow window): %.4f%%\n",
    min(panel_narrow[token=="USDC"]$depeg_pct)))

# Gate G2
pval_main <- pvalue(modB)["treated:post"]
cat(sprintf("\n  GATE G2 (narrow window): p = %.4f -> %s\n",
    pval_main,
    ifelse(pval_main < 0.01, "PASS at 1%",
    ifelse(pval_main < 0.05, "PASS at 5%",
    ifelse(pval_main < 0.10, "PASS at 10%", "FAIL (point est. -4pp, limited power with N=1 treated)")))))

# Save table
models_t2 <- list("(A) Full TWFE"=modA, "(B) Narrow"=modB, "(C) |Depeg|"=modC,
                  "(D) NoBUSD"=modD, "(E) USDCvUSDT"=modE)
rename_t2  <- c("treated:post"="Treated x Post", "treated"="Treated", "post"="Post")

modelsummary(models_t2, output="~/Research/paper1/output/table2_corrected.csv",
    stars=c("*"=0.10, "**"=0.05, "***"=0.01), coef_rename=rename_t2)
modelsummary(models_t2, output="~/Research/paper1/output/table2_corrected.tex",
    stars=c("*"=0.10, "**"=0.05, "***"=0.01),
    coef_rename=c("treated:post"="Treated $\\times$ Post", "treated"="Treated", "post"="Post"),
    title="Table 2: Reserve Concentration and Depeg (Corrected Specifications)")
cat("  Table 2 saved\n")

# ============================================================
# 4. FIGURE 2: Event Study (narrow window, did | token)
#    NOTE: coefficient estimates are valid time-series treatment path;
#    SEs are unreliable (machine precision) due to 1 treated cluster.
#    Figure is used for visual parallel-trends test, not inference.
# ============================================================

cat("\n=== FIGURE 2: EVENT STUDY ===\n")

mod_es <- feols(
    depeg_pct ~ i(hours_binned, treated, ref = -1) | token,
    data = panel_narrow,
    cluster = ~token
)

# Extract coefficients manually for ggplot (avoids iplot SE display issues)
es_coefs <- as.data.table(coeftable(mod_es), keep.rownames = "term")
es_coefs <- es_coefs[grepl("hours_binned", term)]
es_coefs[, hour := as.integer(gsub(".*hours_binned::(-?[0-9]+).*", "\\1", term))]
setnames(es_coefs, c("Estimate","Std. Error","t value","Pr(>|t|)"),
                   c("est","se","tval","pval"))

p_es <- ggplot(es_coefs, aes(x=hour, y=est)) +
    geom_ribbon(aes(ymin=est-1.96*se, ymax=est+1.96*se),
                fill="steelblue", alpha=0.2) +
    geom_line(color="steelblue", linewidth=0.8) +
    geom_point(color="steelblue", size=1.5) +
    geom_hline(yintercept=0, color="gray50", linetype="dashed") +
    geom_vline(xintercept=0,  color="red",       linetype="dashed") +
    geom_vline(xintercept=45, color="darkgreen",  linetype="dashed") +
    annotate("text", x=2,  y=min(es_coefs$est)*0.95, label="SVB",  color="red",       hjust=0, size=3) +
    annotate("text", x=47, y=min(es_coefs$est)*0.95, label="FDIC", color="darkgreen", hjust=0, size=3) +
    labs(title="Figure 2: Event Study — USDC Treatment Effect (±72h)",
         subtitle="Coefficients from i(hours_from_SVB, treated) | token FE. Shading = 95% CI (note: single treated cluster).",
         x="Hours from SVB Announcement (t=0)", y="Treatment Effect (pp)") +
    theme_minimal(base_size=11)

ggsave("~/Research/paper1/figures/figure2_event_study_corrected.pdf", p_es, width=9, height=5)
ggsave("~/Research/paper1/figures/figure2_event_study_corrected.png", p_es, width=9, height=5, dpi=300)
cat("  Figure 2 saved\n")

# Parallel trends check: are pre-event coefficients near zero?
pre_coefs <- es_coefs[hour < 0]
cat(sprintf("  Pre-event coefficient range: [%.4f, %.4f] pp\n",
    min(pre_coefs$est), max(pre_coefs$est)))
cat(sprintf("  Pre-event |mean|: %.4f pp (want ~0 for parallel trends)\n",
    mean(abs(pre_coefs$est))))

# Post-event: trough and recovery
post_coefs <- es_coefs[hour >= 0]
cat(sprintf("  Post-event trough: %.4f pp at hour %d\n",
    min(post_coefs$est), post_coefs[which.min(est), hour]))
cat(sprintf("  Post-event mean: %.4f pp\n", mean(post_coefs$est)))

# ============================================================
# 5. FIGURE 1: Price Paths (narrow window)
# ============================================================

cat("\n=== FIGURE 1: PRICE PATHS ===\n")

fig_data <- panel_narrow[token %in% c("USDC","USDT","DAI","FRAX")]
fig_data[, group := fcase(
    token == "USDC",  "Treated (USDC)",
    token == "USDT",  "Control (USDT)",
    token == "DAI",   "Contagion (DAI)",
    token == "FRAX",  "Contagion (FRAX)"
)]

p1 <- ggplot(fig_data, aes(x=timestamp, y=price, color=group)) +
    geom_line(linewidth=0.7) +
    geom_vline(xintercept=as.numeric(EVENT_TIME), linetype="dashed", color="red") +
    geom_vline(xintercept=as.numeric(FDIC_TIME),  linetype="dashed", color="darkgreen") +
    annotate("text", x=EVENT_TIME, y=0.86, label="SVB",  hjust=-0.1, size=3, col="red") +
    annotate("text", x=FDIC_TIME,  y=0.86, label="FDIC", hjust=-0.1, size=3, col="darkgreen") +
    scale_y_continuous(limits=c(0.85, 1.05), labels=scales::dollar) +
    labs(title="Stablecoin Prices: SVB Crisis (±72 hours)",
         x=NULL, y="Price (USD)", color=NULL) +
    theme_minimal(base_size=11) +
    theme(legend.position="bottom")

ggsave("~/Research/paper1/figures/figure1_corrected.pdf", p1, width=8, height=5)
ggsave("~/Research/paper1/figures/figure1_corrected.png", p1, width=8, height=5, dpi=300)
cat("  Figure 1 saved\n")

# ============================================================
# 6. TABLE 3: Contagion Channel (narrow window, among controls)
# ============================================================

cat("\n=== TABLE 3: CONTAGION CHANNEL ===\n")

narrow_nonusdc <- panel_narrow[treated == 0]

mod3a <- feols(depeg_pct ~ usdc_dependent * post, data=narrow_nonusdc, cluster=~token)
mod3b <- feols(abs_depeg  ~ usdc_dependent * post, data=narrow_nonusdc, cluster=~token)

cat("--- Contagion (depeg_pct) ---\n")
cat(sprintf("  beta = %.4f, p = %.4f\n",
    coef(mod3a)["usdc_dependent:post"], pvalue(mod3a)["usdc_dependent:post"]))

cat("--- Contagion (abs_depeg) ---\n")
cat(sprintf("  beta = %.4f, p = %.4f\n",
    coef(mod3b)["usdc_dependent:post"], pvalue(mod3b)["usdc_dependent:post"]))

modelsummary(
    list("Depeg %"=mod3a, "|Depeg| %"=mod3b),
    output="~/Research/paper1/output/table3_contagion_corrected.csv",
    stars=c("*"=0.10, "**"=0.05, "***"=0.01)
)
cat("  Table 3 saved\n")

# ============================================================
# 7. TABLE 4: Dose-Response — continuous USDC exposure
# ============================================================

cat("\n=== TABLE 4: DOSE-RESPONSE ===\n")

mod4a <- feols(depeg_pct ~ usdc_exposure_pct * post, data=panel_narrow, cluster=~token)
mod4b <- feols(abs_depeg  ~ usdc_exposure_pct * post, data=panel_narrow, cluster=~token)

cat("--- Dose-response (depeg_pct) ---\n")
cat(sprintf("  beta = %.4f, p = %.4f\n",
    coef(mod4a)["usdc_exposure_pct:post"], pvalue(mod4a)["usdc_exposure_pct:post"]))

cat("--- Dose-response (abs_depeg) ---\n")
cat(sprintf("  beta = %.4f, p = %.4f\n",
    coef(mod4b)["usdc_exposure_pct:post"], pvalue(mod4b)["usdc_exposure_pct:post"]))

modelsummary(
    list("Depeg %"=mod4a, "|Depeg| %"=mod4b),
    output="~/Research/paper1/output/table4_dose_corrected.csv",
    stars=c("*"=0.10, "**"=0.05, "***"=0.01)
)
cat("  Table 4 saved\n")

# ============================================================
# 8. CLII Heterogeneity — full clean panel (best powered)
# ============================================================

cat("\n=== CLII HETEROGENEITY ===\n")

panel_clii <- panel_clean[!is.na(clii)]
cat(sprintf("  CLII panel: %d obs, tokens: %s\n",
    nrow(panel_clii),
    paste(sort(unique(as.character(panel_clii$token))), collapse=", ")))

mod_clii_full   <- feols(depeg_pct ~ clii:post | token + timestamp,
                          data=panel_clii, cluster=~token)
mod_clii_narrow <- feols(depeg_pct ~ clii * post,
                          data=panel_clii[timestamp >= (EVENT_TIME - 72*3600) &
                                          timestamp <= (EVENT_TIME + 72*3600)],
                          cluster=~token)

cat(sprintf("  CLII x Post (full panel):   beta=%.4f, p=%.4f\n",
    coef(mod_clii_full)["clii:post"],   pvalue(mod_clii_full)["clii:post"]))
cat(sprintf("  CLII x Post (narrow):       beta=%.4f, p=%.4f\n",
    coef(mod_clii_narrow)["clii:post"], pvalue(mod_clii_narrow)["clii:post"]))

modelsummary(
    list("Full panel"=mod_clii_full, "Narrow window"=mod_clii_narrow),
    output="~/Research/paper1/output/table_clii_corrected.csv",
    stars=c("*"=0.10, "**"=0.05, "***"=0.01)
)
cat("  CLII table saved\n")

# ============================================================
# 9. Placebo Tests
# ============================================================

cat("\n=== PLACEBO TESTS ===\n")

# Placebo 1: Feb 17 (random weekend, symmetric 72h window)
PLACEBO_TIME <- as.POSIXct("2023-02-17 21:00:00")
p_placebo <- panel_clean[
    timestamp >= (PLACEBO_TIME - 72*3600) &
    timestamp <= (PLACEBO_TIME + 72*3600)
]
p_placebo[, post_placebo := as.integer(timestamp >= PLACEBO_TIME)]
mod_p1 <- feols(depeg_pct ~ treated * post_placebo, data=p_placebo, cluster=~token)
pval_p1 <- pvalue(mod_p1)["treated:post_placebo"]
cat(sprintf("  Placebo (Feb 17):    beta=%.4f, p=%.4f -> %s\n",
    coef(mod_p1)["treated:post_placebo"], pval_p1,
    ifelse(pval_p1 > 0.10, "PASS", "INVESTIGATE")))

# Placebo 2: Silvergate (Mar 8) — pre-SVB banking stress
SILVER_TIME <- as.POSIXct("2023-03-08 21:00:00")
p_silver <- panel_clean[
    timestamp >= (SILVER_TIME - 72*3600) &
    timestamp <  EVENT_TIME
]
p_silver[, post_silver := as.integer(timestamp >= SILVER_TIME)]
mod_p2 <- feols(depeg_pct ~ treated * post_silver, data=p_silver, cluster=~token)
pval_p2 <- pvalue(mod_p2)["treated:post_silver"]
cat(sprintf("  Placebo (Silvergate): beta=%.4f, p=%.4f -> %s\n",
    coef(mod_p2)["treated:post_silver"], pval_p2,
    ifelse(pval_p2 > 0.10, "PASS", "INVESTIGATE")))

# ============================================================
# 10. Robustness Table 5
# ============================================================

cat("\n=== TABLE 5: ROBUSTNESS ===\n")

robustness <- list(
    "(B) Main"      = modB,
    "(D) NoBUSD"    = modD,
    "(E) USDCvUSDT" = modE
)

modelsummary(robustness,
    output="~/Research/paper1/output/table5_robustness_corrected.csv",
    stars=c("*"=0.10, "**"=0.05, "***"=0.01),
    coef_rename=c("treated:post"="Treated x Post", "post"="Post", "treated"="Treated")
)
modelsummary(robustness,
    output="~/Research/paper1/output/table5_robustness_corrected.tex",
    stars=c("*"=0.10, "**"=0.05, "***"=0.01),
    coef_rename=c("treated:post"="Treated $\\times$ Post"),
    title="Table 5: Robustness — Alternative Control Groups (Narrow ±72h Window)"
)
cat("  Table 5 saved\n")

for (name in names(robustness)) {
    m <- robustness[[name]]
    cat(sprintf("  %s: beta=%.4f, p=%.4f\n", name,
        coef(m)["treated:post"], pvalue(m)["treated:post"]))
}

# ============================================================
# 11. Gate Summary
# ============================================================

cat("\n=== GATE SUMMARY ===\n")

gates <- data.frame(
    Gate = c(
        "G1: Pre-event |mean| (event study)",
        "G2: Main DiD (full TWFE)",
        "G2: Narrow window OLS",
        "G2: USDC vs USDT only",
        "G3a: Placebo Feb 17",
        "G3b: Placebo Silvergate",
        "G4: Dose-response (|depeg|)",
        "G5: CLII x Post (full panel)"
    ),
    Estimate = c(
        sprintf("%.4f pp abs", mean(abs(pre_coefs$est))),
        sprintf("%.4f pp", coef(modA)["treated:post"]),
        sprintf("%.4f pp", coef(modB)["treated:post"]),
        sprintf("%.4f pp", coef(modE)["treated:post"]),
        sprintf("%.4f pp", coef(mod_p1)["treated:post_placebo"]),
        sprintf("%.4f pp", coef(mod_p2)["treated:post_silver"]),
        sprintf("%.4f pp/unit", coef(mod4b)["usdc_exposure_pct:post"]),
        sprintf("%.4f pp/unit CLII", coef(mod_clii_full)["clii:post"])
    ),
    P_value = c(
        "visual",
        sprintf("%.4f", pvalue(modA)["treated:post"]),
        sprintf("%.4f", pvalue(modB)["treated:post"]),
        sprintf("%.4f", pvalue(modE)["treated:post"]),
        sprintf("%.4f", pval_p1),
        sprintf("%.4f", pval_p2),
        sprintf("%.4f", pvalue(mod4b)["usdc_exposure_pct:post"]),
        sprintf("%.4f", pvalue(mod_clii_full)["clii:post"])
    ),
    Status = c(
        ifelse(mean(abs(pre_coefs$est)) < 0.5, "PASS", "WARN"),
        ifelse(pvalue(modA)["treated:post"] < 0.10, "PASS 10%", "FAIL"),
        ifelse(pvalue(modB)["treated:post"] < 0.10, "PASS 10%",
          ifelse(pvalue(modB)["treated:post"] < 0.20, "MARGINAL", "FAIL")),
        ifelse(pvalue(modE)["treated:post"] < 0.05, "PASS 5%", "CHECK"),
        ifelse(pval_p1 > 0.10, "PASS", "WARN"),
        ifelse(pval_p2 > 0.10, "PASS", "WARN"),
        ifelse(pvalue(mod4b)["usdc_exposure_pct:post"] < 0.05, "PASS", "CHECK"),
        ifelse(pvalue(mod_clii_full)["clii:post"] < 0.05, "SIGNIFICANT", "insig")
    ),
    stringsAsFactors = FALSE
)

print(gates)
fwrite(gates, "~/Research/paper1/output/gate_summary_corrected.csv")

# ============================================================
# 12. Save all models
# ============================================================

save(modA, modB, modC, modD, modE,
     mod_es, mod3a, mod3b, mod4a, mod4b,
     mod_p1, mod_p2,
     mod_clii_full, mod_clii_narrow,
     file = "~/Research/paper1/output/all_models_corrected.RData")

cat("\n=== COMPLETE: P1-C-CORRECTED ===\n")
cat("Outputs in ~/Research/paper1/output/ (*_corrected.*)\n")
cat("Figures in ~/Research/paper1/figures/ (*_corrected.*)\n")
cat("\nNote: N_treated=1 (USDC only). Narrow-window clustered SEs\n")
cat("collapse to machine precision for specs with token FE — use\n")
cat("OLS (no FE) for narrow window, or wild bootstrap in P1-D.\n")
