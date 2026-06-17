from pydantic import BaseModel

class PostMetrics(BaseModel):
    id: str
    likes: int
    comments: int
    reposts: int
    followers: int

class ScoredPost(PostMetrics):
    engagement_score: float
    engagement_rate: float
    outlier_score: float

def compute_engagement_score(likes: int, comments: int, reposts: int) -> float:
    return float(likes + (comments * 2) + (reposts * 3))

def compute_engagement_rate(engagement_score: float, followers: int) -> float:
    return engagement_score / max(followers, 1)  # Division-by-zero guard

def compute_outlier_score(engagement_rate: float, creator_avg_rate: float) -> float:
    return engagement_rate / max(creator_avg_rate, 0.0001)  # Division-by-zero guard

def score_posts(posts: list[PostMetrics], creator_avg_rate: float) -> list[ScoredPost]:
    results = []
    for post in posts:
        eng_score = compute_engagement_score(post.likes, post.comments, post.reposts)
        eng_rate = compute_engagement_rate(eng_score, post.followers)
        outlier = compute_outlier_score(eng_rate, creator_avg_rate)
        results.append(ScoredPost(
            id=post.id,
            likes=post.likes,
            comments=post.comments,
            reposts=post.reposts,
            followers=post.followers,
            engagement_score=eng_score,
            engagement_rate=eng_rate,
            outlier_score=outlier
        ))
    return sorted(results, key=lambda p: p.outlier_score, reverse=True)
