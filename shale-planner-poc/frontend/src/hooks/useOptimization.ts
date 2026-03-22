import { useState } from 'react';
import { apiClient } from '../api/client';
import type { OptimizationRequest, OptimizationResponse } from '../types/api';

export function useOptimization() {
  const [result, setResult] = useState<OptimizationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const suggest = async (payload: OptimizationRequest) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.post<OptimizationResponse>('/optimization/suggest', payload);
      setResult(data);
      return data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Optimization request failed');
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const clear = () => {
    setResult(null);
    setError(null);
  };

  return {
    result,
    loading,
    error,
    suggest,
    clear,
  };
}
