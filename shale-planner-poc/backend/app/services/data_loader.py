from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from app.core.config import Settings
from app.utils.logging import get_logger

logger = get_logger(__name__)

# Config area for future Texas RRC column remapping.
# Keys are canonical names used by this app; values are incoming CSV column names.
LEASE_COLUMN_MAP = {
    "lease_id": "lease_id",
    "lease_name": "lease_name",
    "operator": "operator",
    "county": "county",
    "field_name": "field_name",
    "latitude": "latitude",
    "longitude": "longitude",
}
PRODUCTION_COLUMN_MAP = {
    "lease_id": "lease_id",
    "date": "date",
    "oil_volume_bbl": "oil_volume_bbl",
    "gas_volume_mcf": "gas_volume_mcf",
}

LEASE_REQUIRED_COLUMNS = {
    "lease_id",
    "lease_name",
    "latitude",
    "longitude",
}
LEASE_OPTIONAL_COLUMNS = ["operator", "county", "field_name"]
PROD_REQUIRED_COLUMNS = {
    "lease_id",
    "date",
    "oil_volume_bbl",
    "gas_volume_mcf",
}


class DataLoadError(RuntimeError):
    pass


@dataclass
class DataRepository:
    settings: Settings

    leases_df: pd.DataFrame | None = None
    production_df: pd.DataFrame | None = None
    load_error: str | None = None

    def load_data(self) -> None:
        try:
            self.leases_df = self._load_leases()
            self.production_df = self._load_production()
            self.load_error = None
            logger.info(
                "Loaded data: %s leases and %s production rows",
                len(self.leases_df),
                len(self.production_df),
            )
        except Exception as exc:  # noqa: BLE001
            self.load_error = str(exc)
            logger.exception("Failed to load data")

    @property
    def is_ready(self) -> bool:
        return self.leases_df is not None and self.production_df is not None and self.load_error is None

    def ensure_ready(self) -> None:
        if not self.is_ready:
            if self.load_error:
                raise DataLoadError(
                    f"Data is not available: {self.load_error}. "
                    "Ensure CSVs exist in backend/data/raw or use provided mock files."
                )
            raise DataLoadError("Data is not loaded yet.")

    def _load_leases(self) -> pd.DataFrame:
        path = self.settings.leases_path
        if not path.exists():
            raise FileNotFoundError(f"Missing lease file: {path}")

        df = pd.read_csv(path)
        df = self._apply_column_map(df, LEASE_COLUMN_MAP)
        df = df.copy()
        self._validate_columns(df, LEASE_REQUIRED_COLUMNS, str(path))

        for column in LEASE_OPTIONAL_COLUMNS:
            if column not in df.columns:
                df.loc[:, column] = None

        df.loc[:, "lease_id"] = df["lease_id"].astype(str)
        df.loc[:, "lease_name"] = df["lease_name"].fillna("Unknown Lease").astype(str)

        for col in ["latitude", "longitude"]:
            df.loc[:, col] = pd.to_numeric(df[col], errors="coerce")

        before = len(df)
        df = df.dropna(subset=["latitude", "longitude", "lease_id"]).copy()
        dropped = before - len(df)
        if dropped > 0:
            logger.warning("Dropped %s lease rows with invalid coordinates/lease_id", dropped)

        return df[
            [
                "lease_id",
                "lease_name",
                "operator",
                "county",
                "field_name",
                "latitude",
                "longitude",
            ]
        ].drop_duplicates(subset=["lease_id"])

    def _load_production(self) -> pd.DataFrame:
        path = self.settings.production_path
        if not path.exists():
            raise FileNotFoundError(f"Missing production file: {path}")

        df = pd.read_csv(path)
        df = self._apply_column_map(df, PRODUCTION_COLUMN_MAP)
        df = df.copy()
        self._validate_columns(df, PROD_REQUIRED_COLUMNS, str(path))

        df.loc[:, "lease_id"] = df["lease_id"].astype(str)
        df.loc[:, "date"] = pd.to_datetime(df["date"], errors="coerce")
        df.loc[:, "oil_volume_bbl"] = (
            pd.to_numeric(df["oil_volume_bbl"], errors="coerce").fillna(0.0).clip(lower=0)
        )
        df.loc[:, "gas_volume_mcf"] = (
            pd.to_numeric(df["gas_volume_mcf"], errors="coerce").fillna(0.0).clip(lower=0)
        )

        before = len(df)
        df = df.dropna(subset=["date", "lease_id"]).copy()
        dropped = before - len(df)
        if dropped > 0:
            logger.warning("Dropped %s production rows with invalid date/lease_id", dropped)

        monthly = (
            df.groupby(["lease_id", pd.Grouper(key="date", freq="MS")], as_index=False)[
                ["oil_volume_bbl", "gas_volume_mcf"]
            ]
            .sum()
            .sort_values(["lease_id", "date"])
        )
        return monthly

    @staticmethod
    def _apply_column_map(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
        rename_map = {
            source_name: canonical_name
            for canonical_name, source_name in mapping.items()
            if source_name in df.columns and source_name != canonical_name
        }
        return df.rename(columns=rename_map)

    @staticmethod
    def _validate_columns(df: pd.DataFrame, required: set[str], source_name: str) -> None:
        missing = sorted(required - set(df.columns))
        if missing:
            raise DataLoadError(f"{source_name} is missing required columns: {', '.join(missing)}")

    def get_leases(self) -> pd.DataFrame:
        self.ensure_ready()
        assert self.leases_df is not None
        assert self.production_df is not None

        agg = (
            self.production_df.groupby("lease_id", as_index=False)["oil_volume_bbl"]
            .sum()
            .rename(columns={"oil_volume_bbl": "total_oil_observed_bbl"})
        )

        out = self.leases_df.merge(agg, on="lease_id", how="left")
        out = out.copy()
        out.loc[:, "total_oil_observed_bbl"] = out["total_oil_observed_bbl"].fillna(0.0)
        return out

    def get_lease_metadata(self, lease_id: str) -> pd.Series | None:
        self.ensure_ready()
        assert self.leases_df is not None

        row = self.leases_df.loc[self.leases_df["lease_id"] == lease_id]
        if row.empty:
            return None
        return row.iloc[0]

    def get_lease_production(self, lease_id: str) -> pd.DataFrame:
        self.ensure_ready()
        assert self.production_df is not None

        out = self.production_df.loc[self.production_df["lease_id"] == lease_id].copy()
        return out.sort_values("date")

    def get_all_production(self) -> pd.DataFrame:
        self.ensure_ready()
        assert self.production_df is not None
        return self.production_df.copy()

    def list_lease_ids(self) -> list[str]:
        self.ensure_ready()
        assert self.leases_df is not None
        return self.leases_df["lease_id"].astype(str).tolist()

    def latest_production_date(self) -> pd.Timestamp:
        self.ensure_ready()
        assert self.production_df is not None
        return self.production_df["date"].max()
