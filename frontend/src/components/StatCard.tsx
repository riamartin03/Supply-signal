import {ArrowUpRight,Activity,Database,AlertTriangle,ClipboardCheck,ReceiptText,ShieldCheck} from 'lucide-react';
const icons:any={Activity,Database,AlertTriangle,ClipboardCheck,ReceiptText,ShieldCheck};
export default function StatCard({label,value,hint,icon,tone}:any){const Icon=icons[icon]||Activity;return <div className="stat-card"><div className={`stat-icon ${tone}`}><Icon size={19}/></div><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="stat-hint">{hint}<ArrowUpRight size={13}/></div></div>}
