import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import { PageHeader } from '../../components/Layout';
import StatsCard from '../../components/StatsCard';
import Button from '../../components/Button';
import EmptyState from '../../components/EmptyState';
import { PageLoader } from '../../components/LoadingState';
import { adminApi } from '../../api/client';
import { Users, Shield, CreditCard, FileText, TrendingUp, AlertTriangle, CheckCircle2, Clock, ArrowRight, BarChart3 } from 'lucide-react';

export default function AdminDashboard() {
  const [stats, setStats] = useState({
    totalUsers: 0,
    pendingKyc: 0,
    activeGuarantees: 0,
    activeLoans: 0,
    totalExposure: 0,
    defaultRate: 0,
  });
  const [recentActivity, setRecentActivity] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadDashboardData();
  }, []);

  const loadDashboardData = async () => {
    try {
      const response = await adminApi.getDashboard();
      if (response.data) {
        setStats(response.data.stats || stats);
        setRecentActivity(response.data.recent_activity || []);
      }
    } catch (error) {
      console.error('Error loading dashboard:', error);
    } finally {
      setLoading(false);
    }
  };

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0,
    }).format(amount);
  };

  if (loading) {
    return <PageLoader text="Loading admin dashboard..." color="purple" />;
  }

  const quickActions = [
    { path: '/admin/kyc', icon: Clock, label: 'Review KYC', count: stats.pendingKyc, countLabel: 'pending', color: 'amber' },
    { path: '/admin/users', icon: Users, label: 'Manage Users', count: stats.totalUsers, countLabel: 'users', color: 'purple' },
    { path: '/admin/guarantees', icon: Shield, label: 'Guarantees', count: stats.activeGuarantees, countLabel: 'active', color: 'blue' },
    { path: '/admin/ledger', icon: BarChart3, label: 'View Ledger', count: null, countLabel: 'Audit trail', color: 'green' },
  ];

  const colorMap = {
    amber: { bg: 'bg-amber-50', hover: 'hover:bg-amber-100', text: 'text-amber-600', iconBg: 'bg-amber-100' },
    purple: { bg: 'bg-purple-50', hover: 'hover:bg-purple-100', text: 'text-purple-600', iconBg: 'bg-purple-100' },
    blue: { bg: 'bg-blue-50', hover: 'hover:bg-blue-100', text: 'text-blue-600', iconBg: 'bg-blue-100' },
    green: { bg: 'bg-emerald-50', hover: 'hover:bg-emerald-100', text: 'text-emerald-600', iconBg: 'bg-emerald-100' },
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        title="Admin Dashboard"
        description="Platform overview and management"
        action={
          <Link to="/admin/ledger">
            <Button variant="primary" icon={<FileText size={16} />} className="bg-gradient-to-r from-purple-500 to-purple-400 hover:from-purple-600 hover:to-purple-500 shadow-purple-500/25">
              View Full Ledger
            </Button>
          </Link>
        }
      />

      <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <StatsCard title="Total Users" value={stats.totalUsers} icon={Users} color="purple" />
        <StatsCard title="Pending KYC" value={stats.pendingKyc} icon={Clock} color="amber" />
        <StatsCard title="Active Guarantees" value={stats.activeGuarantees} icon={Shield} color="blue" />
        <StatsCard title="Active Loans" value={stats.activeLoans} icon={CreditCard} color="green" />
        <StatsCard title="Total Exposure" value={formatCurrency(stats.totalExposure)} icon={TrendingUp} color="orange" />
        <StatsCard title="Default Rate" value={`${stats.defaultRate}%`} icon={AlertTriangle} color="red" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Quick Actions</CardTitle>
          </CardHeader>
          <CardContent className="pt-0">
            <div className="grid grid-cols-2 gap-3">
              {quickActions.map((action) => {
                const colors = colorMap[action.color];
                return (
                  <Link 
                    key={action.path}
                    to={action.path} 
                    className={`p-4 ${colors.bg} ${colors.hover} rounded-xl transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md group`}
                  >
                    <div className={`w-10 h-10 ${colors.iconBg} rounded-xl flex items-center justify-center mb-3 transition-transform group-hover:scale-110`}>
                      <action.icon className={colors.text} size={20} />
                    </div>
                    <p className="font-semibold text-slate-900">{action.label}</p>
                    <p className="text-sm text-slate-500 mt-0.5">
                      {action.count !== null ? `${action.count} ${action.countLabel}` : action.countLabel}
                    </p>
                  </Link>
                );
              })}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            action={
              <Link to="/admin/ledger" className="text-sm text-purple-500 hover:text-purple-600 font-semibold flex items-center gap-1">
                View All
                <ArrowRight size={14} />
              </Link>
            }
          >
            <CardTitle>Recent Activity</CardTitle>
          </CardHeader>
          <CardContent className="pt-0">
            {recentActivity.length === 0 ? (
              <EmptyState
                icon="notifications"
                title="No recent activity"
                description="Platform activity will appear here."
                size="sm"
              />
            ) : (
              <div className="space-y-4">
                {recentActivity.map((activity, index) => {
                  const iconConfig = {
                    kyc: { icon: CheckCircle2, bg: 'bg-amber-100', text: 'text-amber-600' },
                    guarantee: { icon: Shield, bg: 'bg-blue-100', text: 'text-blue-600' },
                    loan: { icon: CreditCard, bg: 'bg-emerald-100', text: 'text-emerald-600' },
                  };
                  const config = iconConfig[activity.type] || { icon: FileText, bg: 'bg-slate-100', text: 'text-slate-600' };
                  const Icon = config.icon;
                  
                  return (
                    <div key={index} className="flex items-start gap-3 group">
                      <div className={`w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 ${config.bg} transition-transform group-hover:scale-105`}>
                        <Icon className={config.text} size={18} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm text-slate-900">{activity.description}</p>
                        <p className="text-xs text-slate-400 mt-0.5">{activity.time}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
