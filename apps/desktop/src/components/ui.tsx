import React, { useEffect, useRef } from 'react';
import * as echarts from 'echarts';
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from 'lucide-react';
import { clsx } from 'clsx';

export const Panel: React.FC<{
  children: React.ReactNode;
  className?: string;
  title?: string;
  subtitle?: string;
  right?: React.ReactNode;
}> = ({ children, className, title, subtitle, right }) => (
  <div className={clsx('rounded-xl border border-[#263244] bg-[#111827] shadow-sm', className)}>
    {(title || right) && (
      <div className="flex items-center justify-between gap-3 border-b border-[#263244] px-4 py-3">
        <div>
          {title && <h3 className="text-sm font-semibold text-[#E5E7EB]">{title}</h3>}
          {subtitle && <p className="text-xs text-[#94A3B8] mt-0.5">{subtitle}</p>}
        </div>
        {right}
      </div>
    )}
    <div className="p-4">{children}</div>
  </div>
);

export const Badge: React.FC<{
  children: React.ReactNode;
  tone?: 'default' | 'accent' | 'indigo' | 'success' | 'warning' | 'danger';
  className?: string;
}> = ({ children, tone = 'default', className }) => {
  const styles: Record<string, string> = {
    default: 'bg-[#172233] text-[#94A3B8] border-[#263244]',
    accent: 'bg-[#38BDF8]/15 text-[#38BDF8] border-[#38BDF8]/30',
    indigo: 'bg-[#6366F1]/15 text-[#A5B4FC] border-[#6366F1]/30',
    success: 'bg-[#22C55E]/15 text-[#4ADE80] border-[#22C55E]/30',
    warning: 'bg-[#F59E0B]/15 text-[#FBBF24] border-[#F59E0B]/30',
    danger: 'bg-[#EF4444]/15 text-[#F87171] border-[#EF4444]/30',
  };
  return (
    <span className={clsx('inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium', styles[tone], className)}>
      {children}
    </span>
  );
};

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
    size?: 'sm' | 'md';
  }
> = ({ variant = 'primary', size = 'md', className, ...props }) => {
  const v = {
    primary: 'bg-[#38BDF8] text-[#0B1018] hover:bg-[#7DD3FC] font-semibold disabled:opacity-40',
    secondary: 'bg-[#172233] text-[#E5E7EB] border border-[#263244] hover:bg-[#1E293B] disabled:opacity-40',
    ghost: 'text-[#94A3B8] hover:text-[#E5E7EB] hover:bg-[#172233] disabled:opacity-40',
    danger: 'bg-[#EF4444]/20 text-[#FCA5A5] border border-[#EF4444]/40 hover:bg-[#EF4444]/30 disabled:opacity-40',
  }[variant];
  const s = size === 'sm' ? 'px-2.5 py-1.5 text-xs' : 'px-3.5 py-2 text-xs';
  return (
    <button
      {...props}
      className={clsx('inline-flex items-center justify-center gap-1.5 rounded-lg transition-colors cursor-pointer disabled:cursor-not-allowed', v, s, className)}
    />
  );
};

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  hint?: string;
  tone?: 'accent' | 'success' | 'warning' | 'danger' | 'default';
}> = ({ label, value, hint, tone = 'default' }) => {
  const color = {
    default: 'text-[#E5E7EB]',
    accent: 'text-[#38BDF8]',
    success: 'text-[#22C55E]',
    warning: 'text-[#F59E0B]',
    danger: 'text-[#EF4444]',
  }[tone];
  return (
    <div className="rounded-xl border border-[#263244] bg-[#111827] p-4">
      <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">{label}</div>
      <div className={clsx('mt-1 text-2xl font-bold font-mono', color)}>{value}</div>
      {hint && <div className="mt-1 text-[11px] text-[#94A3B8]">{hint}</div>}
    </div>
  );
};

export const SectionHeader: React.FC<{
  number: string;
  title: string;
  description: string;
  actions?: React.ReactNode;
}> = ({ number, title, description, actions }) => (
  <div className="flex flex-wrap items-start justify-between gap-4 pb-4 border-b border-[#263244]">
    <div>
      <div className="flex items-center gap-2">
        <span className="font-mono text-xs text-[#38BDF8] bg-[#38BDF8]/10 border border-[#38BDF8]/30 px-2 py-0.5 rounded">
          {number}
        </span>
        <h1 className="text-xl font-bold tracking-tight text-[#E5E7EB]">{title}</h1>
      </div>
      <p className="mt-1 text-xs text-[#94A3B8] max-w-3xl">{description}</p>
    </div>
    {actions && <div className="flex items-center gap-2">{actions}</div>}
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#263244] bg-[#0B1018]/60 px-6 py-10 text-center">
    <Info className="h-8 w-8 text-[#38BDF8]/70 mb-2" />
    <h4 className="text-sm font-semibold text-[#E5E7EB]">{title}</h4>
    <p className="mt-1 text-xs text-[#94A3B8] max-w-md">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const BlockedBanner: React.FC<{ title: string; reason: string }> = ({ title, reason }) => (
  <div className="flex items-start gap-3 rounded-lg border border-[#F59E0B]/40 bg-[#F59E0B]/10 p-3 text-xs text-[#FDE68A]">
    <ShieldAlert className="h-4 w-4 shrink-0 text-[#F59E0B] mt-0.5" />
    <div>
      <div className="font-semibold text-[#FBBF24]">{title} (BLOCKED / UNAVAILABLE)</div>
      <div className="mt-0.5 text-[#FDE68A]/90">{reason}</div>
    </div>
  </div>
);

export const EChartBox: React.FC<{ option: echarts.EChartsOption; height?: number }> = ({ option, height = 240 }) => {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current);
    chart.setOption(option);
    const onResize = () => chart.resize();
    window.addEventListener('resize', onResize);
    return () => {
      window.removeEventListener('resize', onResize);
      chart.dispose();
    };
  }, [option]);
  return <div ref={ref} style={{ height }} className="w-full" />;
};

export const inputClass =
  'w-full rounded-lg border border-[#263244] bg-[#0B1018] px-3 py-2 text-xs text-[#E5E7EB] placeholder-[#64748B] focus:border-[#38BDF8] focus:outline-none';
export const labelClass = 'block text-[11px] font-medium text-[#94A3B8] mb-1';

export { AlertTriangle, CheckCircle2 };
