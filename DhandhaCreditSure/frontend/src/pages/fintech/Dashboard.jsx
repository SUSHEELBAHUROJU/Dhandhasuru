import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import { PageHeader } from '../../components/Layout';
import StatusBadge from '../../components/StatusBadge';
import StatsCard from '../../components/StatsCard';
import Button from '../../components/Button';
import EmptyState from '../../components/EmptyState';
import { PageLoader } from '../../components/LoadingState';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '../../components/Table';
import { loansApi } from '../../api/client';
import { CreditCard, Clock, IndianRupee, TrendingUp, ArrowRight, FileText } from 'lucide-react';

export default function FintechDashboard() {
  const [stats, setStats] = useState({
    pendingLoans: 0,
    activeLoans: 0,
    totalDisbursed: 0,
    totalCollected: 0,
  });
  const [pendingLoans, setPendingLoans] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadDashboardData();
  }, []);

  const loadDashboardData = async () => {
    try {
      const response = await loansApi.getAll();
      const loans = Array.isArray(response.data) ? response.data : [];
      
      const pending = loans.filter(l => l.status === 'pending');
      const active = loans.filter(l => l.status === 'active');
      const totalDisbursed = active.reduce((sum, l) => sum + (l.principal_amount || 0), 0);
      
      setStats({
        pendingLoans: pending.length,
        activeLoans: active.length,
        totalDisbursed,
        totalCollected: 0,
      });
      setPendingLoans(pending.slice(0, 5));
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
    return <PageLoader text="Loading NBFC dashboard..." color="blue" />;
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        title="NBFC Dashboard"
        description="Manage loan requests and collections"
        action={
          <Link to="/fintech/loans">
            <Button variant="outline" size="sm" icon={<ArrowRight size={16} />} iconPosition="right" className="border-blue-500 text-blue-500 hover:bg-blue-50">
              View All Loans
            </Button>
          </Link>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatsCard
          title="Pending Requests"
          value={stats.pendingLoans}
          icon={Clock}
          color="amber"
        />
        <StatsCard
          title="Active Loans"
          value={stats.activeLoans}
          icon={CreditCard}
          color="blue"
        />
        <StatsCard
          title="Total Disbursed"
          value={formatCurrency(stats.totalDisbursed)}
          icon={IndianRupee}
          color="green"
        />
        <StatsCard
          title="Collections"
          value={formatCurrency(stats.totalCollected)}
          icon={TrendingUp}
          color="purple"
        />
      </div>

      <Card padding={false}>
        <CardHeader
          action={
            <Link to="/fintech/loans" className="text-sm text-blue-500 hover:text-blue-600 font-semibold flex items-center gap-1">
              View All
              <ArrowRight size={14} />
            </Link>
          }
        >
          <CardTitle>Pending Loan Requests</CardTitle>
        </CardHeader>
        <CardContent noPadding>
          {pendingLoans.length === 0 ? (
            <EmptyState
              icon="credit"
              title="No pending loan requests"
              description="New loan requests will appear here."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow hoverable={false}>
                  <TableHead>Loan ID</TableHead>
                  <TableHead>Retailer</TableHead>
                  <TableHead>Invoice</TableHead>
                  <TableHead>Amount</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {pendingLoans.map((loan) => (
                  <TableRow key={loan.id}>
                    <TableCell highlight>LN-{loan.id}</TableCell>
                    <TableCell>{loan.retailer_name || `Retailer #${loan.retailer_id}`}</TableCell>
                    <TableCell>{loan.invoice_number || `INV-${loan.invoice_id}`}</TableCell>
                    <TableCell highlight>{formatCurrency(loan.principal_amount)}</TableCell>
                    <TableCell>
                      <StatusBadge status={loan.status} />
                    </TableCell>
                    <TableCell>
                      <Button size="sm" variant="ghost" icon={<ArrowRight size={14} />} iconPosition="right" className="text-blue-500 hover:text-blue-600 hover:bg-blue-50">
                        Review
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
