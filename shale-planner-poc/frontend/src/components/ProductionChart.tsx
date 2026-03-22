import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

type SeriesConfig = {
  key: string;
  color: string;
  name: string;
  dashed?: boolean;
};

type ProductionChartProps = {
  title: string;
  data: Record<string, string | number>[];
  xKey: string;
  series: SeriesConfig[];
};

export default function ProductionChart({ title, data, xKey, series }: ProductionChartProps) {
  return (
    <div className="chart-card">
      <h4>{title}</h4>
      <div className="chart-wrap">
        <ResponsiveContainer width="100%" height={260}>
          <LineChart data={data} margin={{ top: 12, right: 10, left: 10, bottom: 16 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey={xKey} minTickGap={22} />
            <YAxis />
            <Tooltip />
            <Legend />
            {series.map((line) => (
              <Line
                key={line.key}
                type="monotone"
                dataKey={line.key}
                stroke={line.color}
                strokeWidth={2}
                dot={false}
                strokeDasharray={line.dashed ? '6 4' : undefined}
                name={line.name}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
