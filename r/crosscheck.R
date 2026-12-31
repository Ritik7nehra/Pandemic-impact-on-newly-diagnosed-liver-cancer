# Recompute the survival and regression results in R, straight from the source file,
# and test the proportional-hazards assumption. Writes aggregate values only.
#
#   Rscript r/crosscheck.R [output.csv]      (run from the repository root)
#
# Nothing is imported from the Python code, so data preparation is checked too.
suppressPackageStartupMessages(library(survival))

args <- commandArgs(trailingOnly = TRUE)
out_path <- if (length(args)) args[1] else "reports/r_crosscheck.csv"

raw <- read.csv("covid-liver.csv", fileEncoding = "CP1252", stringsAsFactors = FALSE,
                strip.white = TRUE, na.strings = c("", "NA"))

d <- data.frame(
  cohort = factor(ifelse(raw$Year == "Prepandemic", "Pre-pandemic", ifelse(raw$Year == "Pandemic", "Pandemic", NA)),
                  levels = c("Pre-pandemic", "Pandemic")),
  type = ifelse(raw$Cancer == "Y", "HCC", ifelse(raw$Cancer == "N", "ICC", NA)),
  age10 = raw$Age / 10,
  male = as.integer(raw$Gender == "M"),
  time = pmax(as.numeric(raw$Survival_fromMDM), 0),
  died = as.integer(raw$Alive_Dead == "Dead")
)
stopifnot(!anyNA(d))
d$pandemic <- as.integer(d$cohort == "Pandemic")

results <- list()
add <- function(section, population, group, statistic, value) {
  results[[length(results) + 1]] <<- data.frame(
    section = section, population = population, group = group, statistic = statistic,
    value = signif(unname(value), 10)
  )
}

# The first time a curve is at or below one half: the median as this project defines it.
first_half <- function(time, curve) {
  reached <- which(curve <= 0.5 + 1e-9)
  if (length(reached)) time[reached[1]] else NA_real_
}

populations <- list("All PLC" = d, "HCC" = d[d$type == "HCC", ], "ICC" = d[d$type == "ICC", ])

for (population in names(populations)) {
  sub <- populations[[population]]

  for (cohort in levels(d$cohort)) {
    one <- sub[sub$cohort == cohort, ]
    fit <- survfit(Surv(time, died) ~ 1, data = one, conf.type = "log-log")
    add("km", population, cohort, "median", first_half(fit$time, fit$surv))
    add("km", population, cohort, "median_low", first_half(fit$time, fit$lower))
    add("km", population, cohort, "median_high", first_half(fit$time, fit$upper))
    for (month in c(6, 9)) {
      add("km", population, cohort, paste0("survival_", month), summary(fit, times = month, extend = TRUE)$surv)
    }
    area <- summary(fit, rmean = 9)$table
    add("km", population, cohort, "rmst_9", area[["rmean"]])
    add("km", population, cohort, "rmst_9_se", area[["se(rmean)"]])
  }

  test <- survdiff(Surv(time, died) ~ cohort, data = sub)
  add("logrank", population, "Change", "p", pchisq(test$chisq, df = 1, lower.tail = FALSE))

  # M21 uses all follow-up; M22 censors everyone at 9 months.
  for (model in c("M21", "M22")) {
    data <- sub
    data$time <- pmax(data$time, 0.01)
    if (model == "M22") {
      data$died <- ifelse(data$time <= 9, data$died, 0L)
      data$time <- pmin(data$time, 9)
    }
    terms <- "pandemic + age10 + male"
    if (population == "All PLC") terms <- paste(terms, "+ strata(type)")
    fit <- coxph(as.formula(paste("Surv(time, died) ~", terms)), data = data, ties = "efron")
    estimate <- summary(fit)
    add("cox", population, model, "hr", estimate$conf.int["pandemic", "exp(coef)"])
    add("cox", population, model, "low", estimate$conf.int["pandemic", "lower .95"])
    add("cox", population, model, "high", estimate$conf.int["pandemic", "upper .95"])
    add("cox", population, model, "p", estimate$coefficients["pandemic", "Pr(>|z|)"])

    check <- cox.zph(fit)$table
    for (term in rownames(check)) {
      add("ph", population, model, paste0(term, "_chisq"), check[term, "chisq"])
      add("ph", population, model, paste0(term, "_df"), check[term, "df"])
      add("ph", population, model, paste0(term, "_p"), check[term, "p"])
    }
  }
}

# Logistic models ------------------------------------------------------------

logistic <- function(name, formula, data) {
  fit <- glm(formula, data = data, family = binomial(), control = glm.control(epsilon = 1e-12, maxit = 100))
  table <- summary(fit)$coefficients
  for (term in rownames(table)) {
    add("logistic", name, term, "coef", table[term, "Estimate"])
    add("logistic", name, term, "se", table[term, "Std. Error"])
  }
  add("logistic", name, "model", "n", nrow(data))
  add("logistic", name, "model", "events", sum(fit$y))
}

everyone <- d
everyone$hcc <- as.integer(d$type == "HCC")
everyone$symptomatic <- as.integer(raw$Mode_Presentation == "Symptomatic")
logistic("symptomatic", symptomatic ~ pandemic + age10 + male + hcc, everyone)

hcc <- d
hcc$bclc <- raw$HCC_BCLC_Stage
hcc$route <- raw$Mode_Presentation
hcc <- hcc[hcc$type == "HCC", ]
stopifnot(!anyNA(hcc$bclc), !anyNA(hcc$route), !any(hcc$died == 0 & hcc$time < 9))
hcc$bclc <- factor(ifelse(hcc$bclc %in% c("0", "A", "B"), "0-B", hcc$bclc), levels = c("0-B", "C", "D"))
hcc$route <- factor(hcc$route, levels = c("Incidental", "Surveillance", "Symptomatic"))
hcc$died_9 <- as.integer(hcc$died == 1 & hcc$time <= 9)
logistic("death_9m_hcc", died_9 ~ pandemic + age10 + male + bclc + route, hcc)

dir.create(dirname(out_path), showWarnings = FALSE, recursive = TRUE)
write.csv(do.call(rbind, results), out_path, row.names = FALSE, quote = TRUE, eol = "\n")
cat(sprintf("Wrote %d values. %s, survival %s.\n", length(results), R.version.string, packageVersion("survival")))
