# Recommendation Rubric

Recommendations should be ranked by:

1. Project type match.
2. User task match.
3. Existing local capability match.
4. Safety posture.
5. Beginner suitability.

If a related skill already exists locally, say that it exists and does not need to be installed again.

Offline recommendations use `recommendation_catalog.yaml`. Online GitHub discovery is allowed only when the user explicitly supplies `--online`; project relevance must outrank popularity, and candidates must be structurally verified before installation is suggested.
