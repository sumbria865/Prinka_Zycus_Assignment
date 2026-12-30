import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

type ActivityPoint = { day: string; count: number }

export default function ActivityChart({ data }: { data: ActivityPoint[] }) {
  return (
    <div className="chart-wrap">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 3, left: -25, bottom: 0 }}>
          <defs>
            <linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#6268E8" stopOpacity={0.2} />
              <stop offset="95%" stopColor="#6268E8" stopOpacity={0.01} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="#EDF0F5" strokeDasharray="3 5" />
          <XAxis dataKey="day" axisLine={false} tickLine={false} tick={{ fill: '#8B95A7', fontSize: 12 }} dy={10} />
          <YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: '#8B95A7', fontSize: 12 }} />
          <Tooltip contentStyle={{ border: '1px solid #E8ECF3', borderRadius: 12, boxShadow: '0 10px 24px #15223816' }} />
          <Area type="monotone" dataKey="count" name="Reviews" stroke="#5B67E8" strokeWidth={2.5} fill="url(#activityFill)" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
