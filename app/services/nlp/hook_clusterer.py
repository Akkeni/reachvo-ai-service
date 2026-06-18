import numpy as np
from dataclasses import dataclass
# pyrefly: ignore [missing-import]
from sentence_transformers import SentenceTransformer
from sklearn.cluster import KMeans
from app.services.nlp.hook_extractor import extract_hook_and_keywords, sanitize_post_text

@dataclass
class ClusterResult:
    top_hooks: list[str]
    pattern_summary: str
    cluster_lift_scores: list[float]

# Pre-load sentence-transformers model at startup
_model = SentenceTransformer("all-MiniLM-L6-v2")

def _get_attr(post, attr: str):
    """Read a field from either a Pydantic model object or a plain dict."""
    if isinstance(post, dict):
        return post.get(attr)
    return getattr(post, attr, None)


class HookClusterer:
    @staticmethod
    def cluster_and_rank(posts: list, n_clusters: int = 5) -> ClusterResult:
        """
        Runs the full NLP pipeline on raw post data:
        1. Extracts hooks (first line) from post text.
        2. Embeds hooks using sentence-transformers (all-MiniLM-L6-v2).
        3. Clusters hook embeddings using KMeans.
        4. Ranks clusters by average outlierScore.
        5. Selects the best hook from each cluster as an exemplar pattern.
        6. Generates a readable pattern summary text.

        Accepts both Pydantic model instances and plain dicts for backward
        compatibility with direct service calls and testing.
        """
        if not posts:
            return ClusterResult(top_hooks=[], pattern_summary="No posts provided.", cluster_lift_scores=[])

        # Extract and sanitize hooks
        hooks_data = []
        for post in posts:
            post_text = _get_attr(post, "post_text") or ""
            post_id = _get_attr(post, "id") or ""
            outlier_score = _get_attr(post, "outlier_score") or 0.0
            clean_text = sanitize_post_text(post_text)
            hook_res = extract_hook_and_keywords(clean_text)
            hooks_data.append({
                "id": post_id,
                "hook": hook_res.hook,
                "outlier_score": float(outlier_score),
                "keywords": hook_res.keywords
            })

        # Fallback if too few posts to run clustering meaningfully
        if len(posts) < 5:
            sorted_hooks = sorted(hooks_data, key=lambda x: x["outlier_score"], reverse=True)
            top_hooks = [h["hook"] for h in sorted_hooks]
            pattern_summary = f"Identified top hooks based on raw engagement lift: {', '.join(top_hooks[:3])}"
            lift_scores = [h["outlier_score"] for h in sorted_hooks]
            return ClusterResult(top_hooks=top_hooks, pattern_summary=pattern_summary, cluster_lift_scores=lift_scores)

        # Generate embeddings
        hooks_list = [h["hook"] for h in hooks_data]
        embeddings = _model.encode(hooks_list)

        # Compute dynamic number of clusters
        computed_clusters = min(n_clusters, max(2, len(posts) // 20))
        
        # Run KMeans
        kmeans = KMeans(n_clusters=computed_clusters, random_state=42, n_init="auto")
        labels = kmeans.fit_predict(embeddings)

        # Group by cluster
        clusters = {}
        for idx, label in enumerate(labels):
            if label not in clusters:
                clusters[label] = []
            clusters[label].append(hooks_data[idx])

        # Compute average lift per cluster and select exemplars
        ranked_clusters = []
        for label, cluster_posts in clusters.items():
            avg_lift = float(np.mean([p["outlier_score"] for p in cluster_posts]))
            # Exemplar is the highest outlier score post in the cluster
            exemplar = max(cluster_posts, key=lambda x: x["outlier_score"])
            ranked_clusters.append({
                "label": label,
                "avg_lift": avg_lift,
                "exemplar_hook": exemplar["hook"],
                "keywords": exemplar["keywords"]
            })

        # Sort clusters by average lift descending
        ranked_clusters.sort(key=lambda x: x["avg_lift"], reverse=True)

        top_hooks = [rc["exemplar_hook"] for rc in ranked_clusters]
        lift_scores = [rc["avg_lift"] for rc in ranked_clusters]

        # Construct a descriptive pattern summary
        summary_lines = []
        for idx, rc in enumerate(ranked_clusters):
            keywords_str = ", ".join(rc["keywords"])
            summary_lines.append(
                f"Pattern {idx + 1} (Avg Outlier Lift: {rc['avg_lift']:.1f}x) focusing on [{keywords_str}]: "
                f"\"{rc['exemplar_hook']}\""
            )
        pattern_summary = "\n".join(summary_lines)

        return ClusterResult(top_hooks=top_hooks, pattern_summary=pattern_summary, cluster_lift_scores=lift_scores)
