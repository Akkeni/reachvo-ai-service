# pyrefly: ignore [missing-import]
import pytest
from app.services.nlp.hook_clusterer import HookClusterer, ClusterResult
from pydantic import BaseModel

class MockPost(BaseModel):
    id: str
    post_text: str
    outlier_score: float

def test_hook_clusterer_insufficient_posts_fallback():
    # Less than 5 posts - should skip KMeans and return sorted list
    posts = [
        MockPost(id="1", post_text="First post hook. Some other content here.", outlier_score=1.5),
        MockPost(id="2", post_text="Second post hook. Content.", outlier_score=5.2),
        MockPost(id="3", post_text="Third post hook. Content.", outlier_score=0.8),
    ]

    res = HookClusterer.cluster_and_rank(posts)
    assert isinstance(res, ClusterResult)
    # Ranks by outlier score descending
    assert res.top_hooks[0] == "Second post hook."
    assert res.top_hooks[1] == "First post hook."
    assert res.top_hooks[2] == "Third post hook."
    assert len(res.top_hooks) == 3
    assert "Identified top hooks based on raw engagement lift" in res.pattern_summary
    assert res.cluster_lift_scores == [5.2, 1.5, 0.8]

def test_hook_clusterer_with_enough_posts():
    # 6 posts - should run clustering
    posts = [
        MockPost(id="1", post_text="AI is changing everything. Let's see how.", outlier_score=1.2),
        MockPost(id="2", post_text="Here is a simple list of AI tools. Read more.", outlier_score=4.5),
        MockPost(id="3", post_text="LLMs are very powerful. Let's learn.", outlier_score=1.5),
        MockPost(id="4", post_text="Why scikit-learn is so popular now. Here is why.", outlier_score=3.0),
        MockPost(id="5", post_text="Another tool in AI space. Let's check.", outlier_score=0.9),
        MockPost(id="6", post_text="Top tools for developer productivity. Listing them.", outlier_score=2.0),
    ]

    res = HookClusterer.cluster_and_rank(posts)
    assert isinstance(res, ClusterResult)
    # Check that we have at least 2 clusters (computed_clusters = min(5, max(2, 6 // 20)) -> min(5, 2) = 2)
    assert len(res.top_hooks) == 2
    assert len(res.cluster_lift_scores) == 2
    # Ensure ranked in descending order of average lift
    assert res.cluster_lift_scores[0] >= res.cluster_lift_scores[1]
    assert "Pattern 1 (Avg Outlier Lift:" in res.pattern_summary

def test_hook_clusterer_empty_posts():
    res = HookClusterer.cluster_and_rank([])
    assert res.top_hooks == []
    assert res.pattern_summary == "No posts provided."
    assert res.cluster_lift_scores == []
