import { useEffect, useMemo, useState } from 'react';
import { apiClient } from '../api/client';
import type { LeaseDetailsResponse, LeaseSummary, LeasesResponse } from '../types/api';

export function useLeases() {
  const [leases, setLeases] = useState<LeaseSummary[]>([]);
  const [leaseCount, setLeaseCount] = useState(0);
  const [totalOilObserved, setTotalOilObserved] = useState(0);
  const [selectedLeaseId, setSelectedLeaseId] = useState<string | null>(null);
  const [selectedLeaseDetails, setSelectedLeaseDetails] = useState<LeaseDetailsResponse | null>(null);

  const [loadingLeases, setLoadingLeases] = useState(true);
  const [loadingDetails, setLoadingDetails] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoadingLeases(true);
      setError(null);
      try {
        const data = await apiClient.get<LeasesResponse>('/leases');
        if (cancelled) return;

        setLeases(data.leases);
        setLeaseCount(data.summary.lease_count);
        setTotalOilObserved(data.summary.total_oil_observed_bbl);
        if (!selectedLeaseId && data.leases.length > 0) {
          setSelectedLeaseId(data.leases[0].lease_id);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Unknown error loading leases');
        }
      } finally {
        if (!cancelled) {
          setLoadingLeases(false);
        }
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedLeaseId) return;

    let cancelled = false;
    const loadDetails = async () => {
      setLoadingDetails(true);
      setError(null);
      try {
        const details = await apiClient.get<LeaseDetailsResponse>(`/leases/${selectedLeaseId}`);
        if (!cancelled) {
          setSelectedLeaseDetails(details);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Unknown error loading lease details');
        }
      } finally {
        if (!cancelled) {
          setLoadingDetails(false);
        }
      }
    };

    void loadDetails();
    return () => {
      cancelled = true;
    };
  }, [selectedLeaseId]);

  const leaseById = useMemo(() => {
    const map = new Map<string, LeaseSummary>();
    for (const lease of leases) {
      map.set(lease.lease_id, lease);
    }
    return map;
  }, [leases]);

  return {
    leases,
    leaseById,
    leaseCount,
    totalOilObserved,
    selectedLeaseId,
    setSelectedLeaseId,
    selectedLeaseDetails,
    loadingLeases,
    loadingDetails,
    error,
  };
}
