"""Base de benchmarks : lecture des lignes d'un projet et résumé de la base partagée."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import ProjectAccess, require_role
from ..ml.benchmarks import as_dict, eligible_benchmarks_query
from ..models import BenchmarkRun
from ..roles import MIN_ROLE

router = APIRouter(tags=["benchmarks"])


@router.get("/projects/{project_id}/benchmarks")
def project_benchmarks(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Lignes de benchmarks du projet, les plus récentes d'abord."""
    where = BenchmarkRun.project_id == access.project.id
    total = db.scalar(select(func.count()).select_from(BenchmarkRun).where(where))
    rows = db.scalars(select(BenchmarkRun).where(where).order_by(BenchmarkRun.id.desc()).limit(limit).offset(offset))
    return {"items": [as_dict(row) for row in rows], "total": total}


@router.get("/projects/{project_id}/benchmarks/summary")
def benchmarks_summary(
    access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Nombre de lignes utilisables par la recommandation, par mode et par source."""
    eligible = eligible_benchmarks_query().subquery()
    counts = db.execute(select(eligible.c.mode, eligible.c.source, func.count()).group_by(eligible.c.mode, eligible.c.source)).all()
    return {
        "total": sum(n for _, _, n in counts),
        "by_mode_source": [{"mode": mode, "source": source, "count": n} for mode, source, n in counts],
    }
