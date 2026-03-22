import { useEffect, useState } from 'react';
import { apiClient } from '../api/client';
import type {
  MlMetricsResponse,
  MlPredictPointResponse,
  MlStatusResponse,
  MlTrainResponse,
} from '../types/api';

export function useModel() {
  const [status, setStatus] = useState<MlStatusResponse | null>(null);
  const [metrics, setMetrics] = useState<MlMetricsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [training, setTraining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = async () => {
    setLoading(true);
    setError(null);
    try {
      const [statusResp, metricsResp] = await Promise.all([
        apiClient.get<MlStatusResponse>('/ml/status'),
        apiClient.get<MlMetricsResponse>('/ml/metrics'),
      ]);
      setStatus(statusResp);
      setMetrics(metricsResp);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load model diagnostics');
    } finally {
      setLoading(false);
    }
  };

  const train = async () => {
    setTraining(true);
    setError(null);
    try {
      const resp = await apiClient.post<MlTrainResponse>('/ml/train', {});
      setStatus(resp.status);
      setMetrics(resp.metrics);
      return resp;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to train model');
      throw err;
    } finally {
      setTraining(false);
    }
  };

  const predictPoint = async (latitude: number, longitude: number) => {
    return apiClient.post<MlPredictPointResponse>('/ml/predict-point', { latitude, longitude });
  };

  useEffect(() => {
    void refresh();
  }, []);

  return {
    status,
    metrics,
    loading,
    training,
    error,
    refresh,
    train,
    predictPoint,
  };
}
