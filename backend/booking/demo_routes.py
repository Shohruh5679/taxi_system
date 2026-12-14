"""Synthetic local fixtures. These measurements must not price real rides."""

from uuid import UUID

AREA_ID = UUID("b07a5391-1d88-4fb0-a95f-6b084ef14e99")
CATEGORY_ID = UUID("5fbdbec9-065f-4a02-8b6f-10fdc175084a")
RULE_ID = UUID("e055b27b-92ea-4e63-a115-403a33aeb109")
POINTS = (
    (UUID("4da5400c-7af8-4932-b81a-d840853120f1"), "Ichan qal’a · Ota darvoza", 41.378631, 60.356410),
    (UUID("6d2a6f80-a8a8-404a-bd9f-543802487e21"), "Xiva vokzali", 41.3764, 60.3741),
    (UUID("0d5a5f14-c74d-4533-a89b-baa6cde919f3"), "Sinov bekati", 41.3843, 60.3691),
)

_ROUTES = {
    frozenset((POINTS[0][0], POINTS[1][0])): (2_400, 420),
    frozenset((POINTS[0][0], POINTS[2][0])): (1_700, 360),
    frozenset((POINTS[1][0], POINTS[2][0])): (1_800, 360),
}


def demo_route(pickup_id, destination_id):
    return _ROUTES.get(frozenset((pickup_id, destination_id)))
