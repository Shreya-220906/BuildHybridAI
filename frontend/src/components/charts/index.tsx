import { ReactNode } from 'react';
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useTranslation } from 'react-i18next';
import { dyn, enumLabel } from '../../lib/dyn';

const C = { brand: '#2ee6cf', urgent: '#ff6b8b', amber: '#ffc247', blue: '#5eb4ff', mute: '#9db2d6', line: '#26396a' };
const PIE = [C.brand, C.blue, C.amber, C.urgent, '#a78bfa', '#f472b6'];
const tip = { contentStyle: { background: '#0d1730', border: '1px solid #26396a', borderRadius: 12, color: '#e6f4f1' }, cursor: { fill: '#ffffff0a' } };
const ax = { stroke: C.mute, fontSize: 12, tickLine: false, axisLine: false };
const Box = ({ title, children, h = 280 }: { title: string; children: ReactNode; h?: number }) => <div className="card"><h3 className="mb-3 text-base">{title}</h3><div style={{ height: h }}>{children}</div></div>;

export function KpiTile({ label, value, tone = 'brand', hint }: { label: string; value: ReactNode; tone?: 'brand' | 'urgent' | 'amber'; hint?: string }) {
  return <div className={`card kpi kpi-${tone}`}><div className="kpi-num font-display text-4xl font-extrabold">{value}</div><div className="mt-1 text-sm text-mute">{label}</div>{hint && <div className="text-xs text-mute/70">{hint}</div>}</div>;
}
export function FunnelChart({ stages }: { stages: { label: string; count: number; drop_pct: number; status_group?: string }[] }) {
  const { t } = useTranslation(); const data = stages.map((s) => ({ ...s, label: s.status_group && t(`staff:enum.${s.status_group}`, { defaultValue: '' }) || enumLabel(s.label) }));
  return <Box title={t('staff:chart.funnel')}><ResponsiveContainer><BarChart data={data} layout="vertical" margin={{ left: 20, right: 30 }}><CartesianGrid stroke={C.line} horizontal={false} /><XAxis type="number" {...ax} /><YAxis type="category" dataKey="label" width={100} {...ax} /><Tooltip {...tip} formatter={(v: number, _n, p: any) => [`${v} (${t('staff:chart.drop', { n: p.payload.drop_pct })})`, t('staff:chart.cases')]} /><Bar dataKey="count" radius={[0, 8, 8, 0]}>{stages.map((_, i) => <Cell key={i} fill={C.brand} fillOpacity={1 - i * 0.09} />)}</Bar></BarChart></ResponsiveContainer></Box>;
}
export function DelayBarChart({ steps }: { steps: { step: string; median_hours: number; p90_hours: number; sla_hours: number; breach_pct: number }[] }) {
  const { t } = useTranslation(); const data = steps.map((s) => ({ ...s, step: enumLabel(s.step) }));
  return <Box title={t('staff:chart.delay')}><ResponsiveContainer><BarChart data={data} margin={{ left: -10 }}><CartesianGrid stroke={C.line} vertical={false} /><XAxis dataKey="step" {...ax} /><YAxis {...ax} /><Tooltip {...tip} /><Legend /><Bar dataKey="median_hours" name={t('staff:chart.median')} fill={C.brand} radius={[6, 6, 0, 0]} /><Bar dataKey="sla_hours" name={t('staff:chart.slaH')} fill={C.amber} radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></Box>;
}
export function DropoffPie({ barriers }: { barriers: { category: string; pct: number }[] }) {
  const { t } = useTranslation();
  return <Box title={t('staff:chart.why')}><ResponsiveContainer><PieChart><Pie data={barriers.map((b) => ({ name: enumLabel(b.category), value: b.pct }))} dataKey="value" innerRadius={55} outerRadius={95} paddingAngle={2} stroke="none">{barriers.map((_, i) => <Cell key={i} fill={PIE[i % PIE.length]} />)}</Pie><Tooltip {...tip} formatter={(v: number) => `${v}%`} /><Legend /></PieChart></ResponsiveContainer></Box>;
}
export function BottleneckHeatTable({ providers }: { providers: { org_id: string; org_name: string; service: string; pending_referrals: number; avg_wait_days: number; acceptance_rate: number; severity: string }[] }) {
  const { t } = useTranslation(); const tone = (s: string) => s === 'HIGH' ? 'bg-urgent/20 text-urgent' : s === 'MEDIUM' ? 'bg-priority/15 text-priority' : 'bg-ok/10 text-ok';
  return <div className="card !p-0 overflow-x-auto"><table className="w-full min-w-[560px]"><thead><tr>{['colProvider', 'colService', 'colPending', 'colWait', 'colAccept', 'colSeverity'].map((h) => <th key={h} className="th">{t(`staff:chart.${h}`)}</th>)}</tr></thead>
    <tbody>{providers.map((p) => <tr key={p.org_id}><td className="td font-semibold">{p.org_name}</td><td className="td">{enumLabel(p.service)}</td><td className="td">{p.pending_referrals}</td><td className="td">{t('staff:ui.days', { n: p.avg_wait_days })}</td><td className="td">{Math.round(p.acceptance_rate * 100)}%</td><td className="td"><span className={`chip border-transparent ${tone(p.severity)}`}>{enumLabel(p.severity)}</span></td></tr>)}</tbody></table></div>;
}
export function TrendLine({ data, keys }: { data: any[]; keys: { key: string; color?: string }[] }) {
  const { t } = useTranslation();
  return <Box title={t('staff:chart.trend')}><ResponsiveContainer><LineChart data={data}><CartesianGrid stroke={C.line} /><XAxis dataKey="x" {...ax} /><YAxis {...ax} /><Tooltip {...tip} />{keys.map((k) => <Line key={k.key} dataKey={k.key} stroke={k.color ?? C.brand} strokeWidth={2.5} dot={false} />)}</LineChart></ResponsiveContainer></Box>;
}
export function FairnessGroupedBars({ dimension, groups }: { dimension: string; groups: { key: string; notified_in_sla_pct: number; closed_pct: number }[] }) {
  const { t } = useTranslation(); const vals = groups.map((g) => g.notified_in_sla_pct); const gap = Math.max(...vals) - Math.min(...vals);
  return <div className="card"><div className="mb-3 flex items-center justify-between"><h3 className="text-base">{t('staff:chart.by', { d: enumLabel(dimension) })}</h3>{gap > 10 && <span className="chip text-priority border-priority/40 bg-priority/10">{t('staff:chart.gap', { n: gap })}</span>}</div>
    <div style={{ height: 240 }}><ResponsiveContainer><BarChart data={groups.map((g) => ({ ...g, key: enumLabel(g.key) }))}><CartesianGrid stroke={C.line} vertical={false} /><XAxis dataKey="key" {...ax} /><YAxis {...ax} domain={[0, 100]} /><Tooltip {...tip} /><Legend /><Bar dataKey="notified_in_sla_pct" name={t('staff:admin.mSla')} fill={C.brand} radius={[6, 6, 0, 0]} /><Bar dataKey="closed_pct" name={t('staff:chart.closedPct')} fill={C.blue} radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div></div>;
}
export function BeforeAfterBars({ data }: { data: { metric: string; baseline: number; with: number }[] }) {
  const { t } = useTranslation();
  return <Box title={t('staff:chart.baseVs')} h={320}><ResponsiveContainer><BarChart data={data}><CartesianGrid stroke={C.line} vertical={false} /><XAxis dataKey="metric" {...ax} /><YAxis {...ax} /><Tooltip {...tip} /><Legend /><Bar dataKey="baseline" name={t('staff:chart.baseline')} fill="#6d7fb0" radius={[6, 6, 0, 0]} /><Bar dataKey="with" name={t('staff:chart.withS2C')} fill={C.brand} radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></Box>;
}
export { ReferenceLine };
