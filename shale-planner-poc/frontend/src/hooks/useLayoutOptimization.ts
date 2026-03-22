import { useState } from 'react';
import { apiClient } from '../api/client';
import type { LayoutOptimizationRequest, LayoutOptimizationResponse } from '../types/api';

export function useLayoutOptimization() {
  const [result, setResult] = useState<LayoutOptimizationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const optimizeLayout = async (payload: LayoutOptimizationRequest) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.post<LayoutOptimizationResponse>('/optimization/layout', payload);
      setResult(data);
      return data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Layout optimization request failed');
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
    optimizeLayout,
    clear,
  };
}
