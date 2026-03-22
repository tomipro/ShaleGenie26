import { useState } from 'react';
import { apiClient } from '../api/client';
import type { ScenarioRequest, ScenarioResponse } from '../types/api';

export function useScenario() {
  const [result, setResult] = useState<ScenarioResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runScenario = async (payload: ScenarioRequest) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.post<ScenarioResponse>('/scenario/simulate', payload);
      setResult(data);
      return data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Scenario request failed');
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
    runScenario,
    clear,
  };
}
