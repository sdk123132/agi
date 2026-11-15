from pathlib import Path
import json
out = {
    "probe": "lit_verify", "date": "2026-11-15", "docs": "1324/1325",
    "method": "WebFetch arxiv abs pages, verify title/authors/version/key quotes vs LIT archive",
    "checks": {
        "DGM_2505.22954": {
            "title_match": True,
            "title": "Darwin Godel Machine: Open-Ended Evolution of Self-Improving Agents",
            "authors_match": True, "authors": "Zhang, Hu, Lu, Lange, Clune",
            "versions_match": True, "versions": "v1 2025-05-29 / v2 2025-09-26 / v3 2026-03-12",
            "philosophy_quote_verified": True,
            "quotes": ["proving that most changes are net beneficial is impossible in practice",
                       "empirically validates each change using coding benchmarks",
                       "maintains an archive of generated coding agents"],
            "comments_no_venue": True,
            "note": "LIT conservative wording (decision unverified) correct; SWE-bench 20.0->50.0 / Polyglot 14.2->30.7 abs-level"
        },
        "H1_2607.24300": {
            "title_match": True,
            "title": "Self-Authored Verification Is Unreliable in Heuristic Self-Improving Agents",
            "authors_match": True, "authors": "Guo, Cao, Yuan, Wang, Wang, Wang",
            "SEAL_verified": True, "verifier_deployment_gap_verified": True,
            "note": "SEAL = Sealed Exogenous Acceptance Loop, fixed harness-side audit, agent cannot author/inspect"
        },
        "H2_2604.20728": {
            "title_match": True,
            "title": "Interval POMDP Shielding for Imperfect-Perception Agents",
            "authors_match": True, "authors": "Scarbro, Mangal",
            "versions_match": True, "versions": "v1 2026-04-22 / v2 2026-08-19",
            "finite_horizon_guarantee_verified": True,
            "note": "true perception within learned intervals => every admitted action meets safety lower bound (probabilistic over training data)"
        }
    },
    "all_core_verified": True,
    "verdict": "V1_replicates",
    "note": "abs-level verification of key quotes/titles (not full-text sentence-by-sentence); "
            "DGM HTML v1 deep-read by GLM (this verify abs-level); H7 four PLACEHOLDER unverified (not in manuscript); "
            "OpenReview decision unverified (API 403); 2309.05999 Nature MI record from search not original page (owner final check); "
            "literature verification NOT experiment NOT adoption; search terms public titles/IDs only"
}
Path("results/lit_verify_20261115.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("verdict", out["verdict"], "all_core_verified", out["all_core_verified"])
print("wrote results/lit_verify_20261115.json")