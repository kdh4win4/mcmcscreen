import numpy as np
import pymc as pm
import arviz as az
from datetime import datetime, timezone


class MCMCScreener:
    """
    Bayesian MCMC-based drug candidate screener with uncertainty quantification.
    Ranks candidates by posterior efficacy estimates and flags unreliable predictions.
    """

    def __init__(self, n_samples=1000, n_chains=2, random_seed=42):
        self.n_samples = n_samples
        self.n_chains = n_chains
        self.random_seed = random_seed
        self.trace = None
        self.results = None

    def fit(self, concentrations, responses, compound_id="unknown"):
        """
        Fit a Bayesian dose-response (Hill equation) model via MCMC.

        Parameters
        ----------
        concentrations : array-like
            Drug concentrations (e.g., in uM)
        responses : array-like
            Observed responses (e.g., % inhibition, 0-100)
        compound_id : str
            Identifier for the drug candidate
        """
        self.compound_id = compound_id
        conc = np.array(concentrations, dtype=float)
        resp = np.array(responses, dtype=float)

        with pm.Model() as model:
            # Priors
            ic50 = pm.LogNormal("ic50", mu=0, sigma=1)
            hill = pm.HalfNormal("hill", sigma=2)
            top = pm.Beta("top", alpha=9, beta=1)
            bottom = pm.Beta("bottom", alpha=1, beta=9)
            sigma = pm.HalfNormal("sigma", sigma=10)

            # Hill equation
            mu = bottom + (top - bottom) / (1 + (ic50 / conc) ** hill)

            # Likelihood
            obs = pm.Normal("obs", mu=mu * 100, sigma=sigma, observed=resp)

            # Sample
            self.trace = pm.sample(
                self.n_samples,
                chains=self.n_chains,
                random_seed=self.random_seed,
                progressbar=True,
                return_inferencedata=True,
            )

        self.results = self._summarize()
        return self

    def _summarize(self):
        """Extract posterior summary with uncertainty metrics."""
        summary = az.summary(self.trace, var_names=["ic50", "hill", "top", "bottom"])
        ic50_samples = self.trace.posterior["ic50"].values.flatten()

        return {
            "compound_id": self.compound_id,
            "ic50_mean": float(np.mean(ic50_samples)),
            "ic50_sd": float(np.std(ic50_samples)),
            "ic50_hdi_3%": float(np.percentile(ic50_samples, 3)),
            "ic50_hdi_97%": float(np.percentile(ic50_samples, 97)),
            "uncertainty_cv": float(np.std(ic50_samples) / np.mean(ic50_samples)),
            "reliable": float(np.std(ic50_samples) / np.mean(ic50_samples)) < 0.3,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "n_samples": self.n_samples,
            "n_chains": self.n_chains,
            "random_seed": self.random_seed,
        }

    def screen(self, candidates):
        """
        Screen multiple candidates and rank by IC50 with uncertainty flags.

        Parameters
        ----------
        candidates : list of dict
            Each dict: {"id": str, "concentrations": list, "responses": list}

        Returns
        -------
        list of dict, sorted by ic50_mean ascending
        """
        all_results = []
        for c in candidates:
            self.fit(c["concentrations"], c["responses"], compound_id=c["id"])
            all_results.append(self.results.copy())

        ranked = sorted(all_results, key=lambda x: x["ic50_mean"])
        return ranked

    def to_manifest(self):
        """Return results as archivable manifest dict."""
        if self.results is None:
            raise ValueError("Run fit() or screen() first.")
        return {
            "mcmcscreen_version": "0.1.0",
            "compound_id": self.results["compound_id"],
            "ic50_mean_uM": self.results["ic50_mean"],
            "ic50_sd_uM": self.results["ic50_sd"],
            "ic50_hdi_94pct": [
                self.results["ic50_hdi_3%"],
                self.results["ic50_hdi_97%"],
            ],
            "uncertainty_cv": self.results["uncertainty_cv"],
            "reliable": self.results["reliable"],
            "mcmc_config": {
                "n_samples": self.results["n_samples"],
                "n_chains": self.results["n_chains"],
                "random_seed": self.results["random_seed"],
            },
            "timestamp": self.results["timestamp"],
        }
