import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { fetchCsv, groupAverage, uniqueValues } from "../lib/csv";

const PALETTE = ["#e8a33d", "#5fb89c", "#d96464", "#4C72B0", "#8172B2"];

function colorFor(model, index = 0) {
  const map = {
    llama3: "#e8a33d",
    "llama3.2:3b": "#e8a33d",
    phi3: "#5fb89c",
    "phi4-mini": "#5fb89c",
    mistral: "#d96464",
    "mistral:7b": "#d96464",
  };
  return map[model] || PALETTE[index % PALETTE.length];
}

function ChartCard({ title, subtitle, children, empty }) {
  return (
    <div className="chart-card">
      <div className="chart-card__head">
        <h3>{title}</h3>
        {subtitle && <p>{subtitle}</p>}
      </div>
      <div className="chart-card__body">
        {empty ? <div className="chart-card__empty">{empty}</div> : children}
      </div>
    </div>
  );
}

const tooltipStyle = {
  background: "#181d24",
  border: "1px solid #262d38",
  borderRadius: 8,
  fontSize: 12,
  fontFamily: "JetBrains Mono, monospace",
};

export default function DashboardView() {
  const [phase1, setPhase1] = useState(null);
  const [phase2, setPhase2] = useState(null);
  const [phase3, setPhase3] = useState(null);
  const [phase4, setPhase4] = useState(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    Promise.all([
      fetchCsv("/data/phase1_benchmarks.csv"),
      fetchCsv("/data/phase2_json_reliability.csv"),
      fetchCsv("/data/phase3_temperature_summary.csv"),
      fetchCsv("/data/phase4_comparison_metrics.csv"),
    ])
      .then(([p1, p2, p3, p4]) => {
        setPhase1(p1);
        setPhase2(p2);
        setPhase3(p3);
        setPhase4(p4);
      })
      .finally(() => {
        setLoaded(true);
      });
  }, []);

  if (!loaded) {
    return (
      <div className="dashboard-loading">Loading benchmark metrics...</div>
    );
  }

  const noData = !phase1 && !phase2 && !phase3 && !phase4;

  return (
    <div className="dashboard-view">
      {noData && (
        <div className="dashboard-empty">
          <p>
            No benchmark records found in <code>public/data/</code>.
          </p>
          <p>
            Run the benchmark suite and sync the generated CSVs to visual
            analytics.
          </p>
        </div>
      )}

      {phase1 && <Phase1Charts rows={phase1} />}
      {phase2 && <Phase2Chart rows={phase2} />}
      {phase3 && <Phase3Chart rows={phase3} />}
      {phase4 && <Phase4Charts rows={phase4} />}
    </div>
  );
}

function Phase1Charts({ rows }) {
  const models = uniqueValues(rows, "model");
  const tps = groupAverage(rows, "model", "tokens_per_second");
  const latency = groupAverage(rows, "model", "total_seconds");
  const ttft = groupAverage(rows, "model", "ttft_seconds");

  const tpsData = models.map((m) => ({ model: m, value: tps[m] || 0 }));
  const latencyData = models.map((m) => ({ model: m, value: latency[m] || 0 }));
  const ttftData = models.map((m) => ({ model: m, value: ttft[m] || 0 }));

  return (
    <section className="dashboard-section">
      <h2>Inference Performance</h2>
      <div className="chart-grid">
        <ChartCard
          title="Tokens / second"
          subtitle="Higher generation throughput is better"
        >
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={tpsData}>
              <CartesianGrid
                strokeDasharray="3 3"
                stroke="#262d38"
                vertical={false}
              />
              <XAxis dataKey="model" stroke="#5c6573" fontSize={11} />
              <YAxis stroke="#5c6573" fontSize={11} />
              <Tooltip
                contentStyle={tooltipStyle}
                cursor={{ fill: "rgba(255,255,255,0.03)" }}
              />
              <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                {tpsData.map((d, i) => (
                  <Cell key={d.model} fill={colorFor(d.model, i)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Avg Latency (s)"
          subtitle="Lower end-to-end time is better"
        >
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={latencyData}>
              <CartesianGrid
                strokeDasharray="3 3"
                stroke="#262d38"
                vertical={false}
              />
              <XAxis dataKey="model" stroke="#5c6573" fontSize={11} />
              <YAxis stroke="#5c6573" fontSize={11} />
              <Tooltip
                contentStyle={tooltipStyle}
                cursor={{ fill: "rgba(255,255,255,0.03)" }}
              />
              <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                {latencyData.map((d, i) => (
                  <Cell key={d.model} fill={colorFor(d.model, i)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Time to First Token (s)"
          subtitle="Perceived model responsiveness"
        >
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={ttftData}>
              <CartesianGrid
                strokeDasharray="3 3"
                stroke="#262d38"
                vertical={false}
              />
              <XAxis dataKey="model" stroke="#5c6573" fontSize={11} />
              <YAxis stroke="#5c6573" fontSize={11} />
              <Tooltip
                contentStyle={tooltipStyle}
                cursor={{ fill: "rgba(255,255,255,0.03)" }}
              />
              <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                {ttftData.map((d, i) => (
                  <Cell key={d.model} fill={colorFor(d.model, i)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>
    </section>
  );
}

function Phase2Chart({ rows }) {
  const models = uniqueValues(rows, "model");
  const data = models.map((m) => {
    const mRows = rows.filter((r) => r.model === m);
    const total = mRows.length;
    const firstTry = mRows.filter(
      (r) => r.success === "True" && String(r.attempts) === "1",
    ).length;
    const retryRescued = mRows.filter(
      (r) => r.success === "True" && String(r.attempts) !== "1",
    ).length;
    const failed = total - firstTry - retryRescued;
    return {
      model: m,
      "first-try": total ? Math.round((100 * firstTry) / total) : 0,
      "retry-rescued": total ? Math.round((100 * retryRescued) / total) : 0,
      failed: total ? Math.round((100 * failed) / total) : 0,
    };
  });

  return (
    <section className="dashboard-section">
      <h2>JSON Reliability & Schema Recovery</h2>
      <div className="chart-grid chart-grid--wide">
        <ChartCard
          title="Structured output adherence"
          subtitle="% of trials per model"
        >
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data} layout="vertical">
              <CartesianGrid
                strokeDasharray="3 3"
                stroke="#262d38"
                horizontal={false}
              />
              <XAxis type="number" stroke="#5c6573" fontSize={11} unit="%" />
              <YAxis
                type="category"
                dataKey="model"
                stroke="#5c6573"
                fontSize={11}
                width={90}
              />
              <Tooltip
                contentStyle={tooltipStyle}
                cursor={{ fill: "rgba(255,255,255,0.03)" }}
              />
              <Legend
                wrapperStyle={{
                  fontSize: 11,
                  fontFamily: "JetBrains Mono, monospace",
                }}
              />
              <Bar dataKey="first-try" stackId="a" fill="#5fb89c" />
              <Bar dataKey="retry-rescued" stackId="a" fill="#e8a33d" />
              <Bar
                dataKey="failed"
                stackId="a"
                fill="#d96464"
                radius={[0, 4, 4, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>
    </section>
  );
}

function Phase3Chart({ rows }) {
  const models = uniqueValues(rows, "model");
  const temps = uniqueValues(rows, "temperature").sort(
    (a, b) => parseFloat(a) - parseFloat(b),
  );

  const data = temps.map((t) => {
    const point = { temperature: t };
    models.forEach((m) => {
      const matching = rows.filter((r) => r.model === m && r.temperature === t);
      const avg =
        matching.reduce(
          (sum, r) => sum + parseFloat(r.consistency_score || 0),
          0,
        ) / (matching.length || 1);
      point[m] = Math.round(avg * 1000) / 1000;
    });
    return point;
  });

  return (
    <section className="dashboard-section">
      <h2>Temperature vs. Determinism</h2>
      <div className="chart-grid chart-grid--wide">
        <ChartCard
          title="Output similarity vs. temperature"
          subtitle="1.0 = identical generations across repeats"
        >
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#262d38" />
              <XAxis dataKey="temperature" stroke="#5c6573" fontSize={11} />
              <YAxis domain={[0, 1]} stroke="#5c6573" fontSize={11} />
              <Tooltip contentStyle={tooltipStyle} />
              <Legend
                wrapperStyle={{
                  fontSize: 11,
                  fontFamily: "JetBrains Mono, monospace",
                }}
              />
              {models.map((m, i) => (
                <Line
                  key={m}
                  type="monotone"
                  dataKey={m}
                  stroke={colorFor(m, i)}
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>
    </section>
  );
}

function Phase4Charts({ rows }) {
  const models = uniqueValues(rows, "model");
  const categories = uniqueValues(rows, "category");

  const data = categories.map((cat) => {
    const point = { category: cat };
    models.forEach((m) => {
      const matching = rows.filter((r) => r.model === m && r.category === cat);
      const vals = matching
        .map((r) => parseFloat(r.tokens_per_second))
        .filter((v) => !Number.isNaN(v));
      point[m] = vals.length
        ? Math.round((vals.reduce((a, b) => a + b, 0) / vals.length) * 10) / 10
        : 0;
    });
    return point;
  });

  return (
    <section className="dashboard-section">
      <h2>Domain Category Throughput</h2>
      <div className="chart-grid chart-grid--wide">
        <ChartCard
          title="Throughput (TPS) across tasks"
          subtitle="Reasoning, Coding, Summarization, JSON, Knowledge"
        >
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={data}>
              <CartesianGrid
                strokeDasharray="3 3"
                stroke="#262d38"
                vertical={false}
              />
              <XAxis dataKey="category" stroke="#5c6573" fontSize={11} />
              <YAxis stroke="#5c6573" fontSize={11} />
              <Tooltip
                contentStyle={tooltipStyle}
                cursor={{ fill: "rgba(255,255,255,0.03)" }}
              />
              <Legend
                wrapperStyle={{
                  fontSize: 11,
                  fontFamily: "JetBrains Mono, monospace",
                }}
              />
              {models.map((m, i) => (
                <Bar
                  key={m}
                  dataKey={m}
                  fill={colorFor(m, i)}
                  radius={[4, 4, 0, 0]}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>
    </section>
  );
}
