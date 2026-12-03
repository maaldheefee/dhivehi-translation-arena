from flask import Blueprint, render_template, session

from app.decorators import login_required
from app.services.stats_service import (
    calculate_base_model_groups,
    calculate_global_stats,
    calculate_model_scores,
    calculate_query_difficulty_distribution,
    get_cost_breakdown,
    get_monthly_spending_stats,
)

stats_bp = Blueprint("stats", __name__)


@stats_bp.route("/")
@login_required
def stats() -> str:
    """Renders the statistics page with model performance data."""
    username = session.get("username", "Guest")
    model_scores = calculate_model_scores()
    base_model_groups = calculate_base_model_groups()
    global_stats = calculate_global_stats()
    spending_stats = get_monthly_spending_stats()
    cost_breakdown = get_cost_breakdown()
    query_difficulty = calculate_query_difficulty_distribution()

    # Prepare data for the Chart.js graph
    # The list is already sorted by rank from the service
    chart_labels = [score["model_name"] for score in model_scores]
    chart_data = [score["average_score"] for score in model_scores]
    total_votes = sum(score["votes_cast"] for score in model_scores)

    return render_template(
        "stats.html",
        model_scores=model_scores,
        base_model_groups=base_model_groups,
        global_stats=global_stats,
        spending_stats=spending_stats,
        cost_breakdown=cost_breakdown,
        query_difficulty=query_difficulty,
        username=username,
        chart_labels=chart_labels,
        chart_data=chart_data,
        total_votes=total_votes,
    )
