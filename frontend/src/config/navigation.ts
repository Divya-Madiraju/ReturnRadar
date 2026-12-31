import type { LucideIcon } from "lucide-react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Boxes,
  CheckCircle2,
  ClipboardCheck,
  DollarSign,
  FileBarChart2,
  GitBranch,
  LayoutDashboard,
  MessageSquareText,
  PackageSearch,
  Settings,
  ShieldAlert,
  ShieldCheck,
  TrendingUp,
  Truck,
  Users,
  UserCog,
} from "lucide-react";

export interface NavItem {
  path: string;
  label: string;
  icon: LucideIcon;
  permission?: string;
}

export interface NavSection {
  title: string;
  items: NavItem[];
}

export const NAV_SECTIONS: NavSection[] = [
  {
    title: "Return Intelligence",
    items: [
      { path: "/", label: "Overview Dashboard", icon: LayoutDashboard },
      { path: "/returns", label: "Return Management", icon: PackageSearch },
      { path: "/return-analytics", label: "Return Analytics", icon: BarChart3 },
      { path: "/products", label: "Product Intelligence", icon: Boxes },
      { path: "/customers", label: "Customer Intelligence", icon: Users },
      { path: "/suppliers", label: "Supplier Analytics", icon: ClipboardCheck },
      { path: "/financials", label: "Financial Analytics", icon: DollarSign, permission: "financials:read" },
    ],
  },
  {
    title: "ML & Root Cause AI",
    items: [
      { path: "/forecasting", label: "Return Forecasting", icon: TrendingUp },
      { path: "/risk-prediction", label: "Return Risk Prediction", icon: Activity },
      { path: "/anomalies", label: "Anomaly Detection", icon: AlertTriangle },
      { path: "/root-causes", label: "Root Cause Analysis", icon: GitBranch },
      { path: "/recommendations", label: "Recommendations", icon: CheckCircle2 },
    ],
  },
  {
    title: "Operations & Governance",
    items: [
      { path: "/inspections", label: "Return Inspection", icon: ShieldCheck },
      { path: "/logistics", label: "Return Logistics", icon: Truck },
      { path: "/feedback", label: "Customer Feedback", icon: MessageSquareText },
      { path: "/policies", label: "Return Policy Management", icon: ShieldAlert },
      { path: "/reports", label: "Reports", icon: FileBarChart2 },
      { path: "/notifications", label: "Notifications", icon: Bell },
    ],
  },
  {
    title: "Administration",
    items: [
      { path: "/users", label: "User & Role Management", icon: UserCog, permission: "admin:users" },
      { path: "/settings", label: "Settings", icon: Settings },
    ],
  },
];
