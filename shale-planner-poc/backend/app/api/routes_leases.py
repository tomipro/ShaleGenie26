from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.models.schemas import (
    DeclineFitSummary,
    FitPoint,
    ForecastPoint,
    LeaseDetailsResponse,
    LeasesOverview,
    LeasesResponse,
    LeaseSummary,
    ProductionPoint,
)
from app.services.data_loader import DataLoadError, DataRepository
from app.services.decline import fit_exponential_decline, forecast_exponential
from app.utils.time_series import month_starts, next_month_start

router = APIRouter(tags=["leases"])


@router.get("/leases", response_model=LeasesResponse)
def get_leases(request: Request) -> LeasesResponse:
    repo: DataRepository = request.app.state.repo
    try:
        leases_df = repo.get_leases()
    except DataLoadError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    leases = [LeaseSummary(**row) for row in leases_df.to_dict(orient="records")]
    total_oil = float(leases_df["total_oil_observed_bbl"].sum()) if not leases_df.empty else 0.0

    return LeasesResponse(
        leases=leases,
        summary=LeasesOverview(lease_count=len(leases), total_oil_observed_bbl=total_oil),
    )


@router.get("/leases/{lease_id}", response_model=LeaseDetailsResponse)
def get_lease_detail(lease_id: str, request: Request, months_forecast: int = 24) -> LeaseDetailsResponse:
    repo: DataRepository = request.app.state.repo

    try:
        lease = repo.get_lease_metadata(lease_id)
        if lease is None:
            raise HTTPException(status_code=404, detail=f"Lease not found: {lease_id}")

        prod = repo.get_lease_production(lease_id)
    except DataLoadError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    fit = fit_exponential_decline(prod["oil_volume_bbl"])

    observed_points = [
        ProductionPoint(
            date=row["date"].date().isoformat(),
            oil_volume_bbl=float(row["oil_volume_bbl"]),
            gas_volume_mcf=float(row["gas_volume_mcf"]),
        )
        for _, row in prod.iterrows()
    ]

    observed_vs_fit = [
        FitPoint(
            date=prod.iloc[i]["date"].date().isoformat(),
            observed_oil_bbl=float(prod.iloc[i]["oil_volume_bbl"]),
            fitted_oil_bbl=float(fit.fitted_observed[i]),
        )
        for i in range(len(prod))
    ]

    latest_observed = float(prod["oil_volume_bbl"].iloc[-1]) if not prod.empty else 0.0
    forecast_values = forecast_exponential(latest_observed, fit.decline_rate_monthly, months_forecast)

    if prod.empty:
        start_month = month_starts(next_month_start(repo.latest_production_date()), months_forecast)
    else:
        start_month = month_starts(next_month_start(prod["date"].max()), months_forecast)

    forecast = [
        ForecastPoint(date=start_month[i].isoformat(), oil_volume_bbl=float(forecast_values[i]))
        for i in range(len(forecast_values))
    ]

    observed_cum = float(prod["oil_volume_bbl"].sum())
    forecast_cum = float(forecast_values.sum())

    return LeaseDetailsResponse(
        lease=LeaseSummary(
            lease_id=str(lease["lease_id"]),
            lease_name=str(lease["lease_name"]),
            operator=None if lease.get("operator") is None else str(lease["operator"]),
            county=None if lease.get("county") is None else str(lease["county"]),
            field_name=None if lease.get("field_name") is None else str(lease["field_name"]),
            latitude=float(lease["latitude"]),
            longitude=float(lease["longitude"]),
            total_oil_observed_bbl=observed_cum,
        ),
        monthly_production=observed_points,
        observed_vs_fit=observed_vs_fit,
        forecast=forecast,
        decline_summary=DeclineFitSummary(
            method=fit.method,
            fallback_used=fit.fallback_used,
            qi=float(fit.qi),
            decline_rate_monthly=float(fit.decline_rate_monthly),
            observed_cumulative_bbl=observed_cum,
            forecast_cumulative_bbl=forecast_cum,
            eur_bbl=observed_cum + forecast_cum,
        ),
    )
