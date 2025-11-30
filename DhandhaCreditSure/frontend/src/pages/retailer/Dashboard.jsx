import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import { PageHeader } from '../../components/Layout';
import StatusBadge from '../../components/StatusBadge';
import StatsCard from '../../components/StatsCard';
import Button from '../../components/Button';
import Alert from '../../components/Alert';
import EmptyState from '../../components/EmptyState';
import { PageLoader } from '../../components/LoadingState';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '../../components/Table';
import { kycApi, creditApi, invoiceApi } from '../../api/client';
import { CreditCard, FileText, AlertCircle, TrendingUp, Clock, Wallet, ArrowRight, CheckCircle2 } from 'lucide-react';

export default function RetailerDashboard() {
  const { user } = useAuth();
  const [stats, setStats] = useState({
    kycStatus: 'pending',
    creditLimit: 0,
    availableCredit: 0,
    activeInvoices: 0,
    overdueInvoices: 0,
    totalDue: 0,
  });
  const [recentInvoices, setRecentInvoices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [needsOnboarding, setNeedsOnboarding] = useState(false);

  useEffect(() => {
    loadDashboardData();
  }, []);

  const loadDashboardData = async () => {
    try {
      const [kycRes, creditRes, invoicesRes] = await Promise.allSettled([
        kycApi.getStatus(),
        creditApi.getMyLimit(),
        invoiceApi.getAll(),
      ]);

      const newStats = { ...stats };
      
      if (kycRes.status === 'fulfilled') {
        newStats.kycStatus = kycRes.value.data.kyc_status || 'pending';
      } else if (kycRes.status === 'rejected' && kycRes.reason?.response?.status === 404) {
        setNeedsOnboarding(true);
        newStats.kycStatus = 'not_started';
      }
      
      if (creditRes.status === 'fulfilled') {
        newStats.creditLimit = creditRes.value.data.limit_total || 0;
        newStats.availableCredit = creditRes.value.data.limit_available || 0;
      }
      
      if (invoicesRes.status === 'fulfilled' && invoicesRes.value.data) {
        const invoices = Array.isArray(invoicesRes.value.data) ? invoicesRes.value.data : [];
        newStats.activeInvoices = invoices.filter(i => i.status === 'active').length;
        newStats.overdueInvoices = invoices.filter(i => i.status === 'overdue').length;
        newStats.totalDue = invoices
          .filter(i => ['active', 'overdue'].includes(i.status))
          .reduce((sum, i) => sum + (i.total_amount || 0), 0);
        setRecentInvoices(invoices.slice(0, 5));
      } else if (invoicesRes.status === 'rejected' && invoicesRes.reason?.response?.status === 404) {
        setNeedsOnboarding(true);
      }

      setStats(newStats);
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
    return <PageLoader text="Loading your dashboard..." />;
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        title="Welcome back!"
        description="Here's your business overview"
        action={
          <Link to="/retailer/invoices">
            <Button variant="outline" size="sm" icon={<ArrowRight size={16} />} iconPosition="right">
              View All Invoices
            </Button>
          </Link>
        }
      />

      {needsOnboarding && (
        <Alert
          variant="info"
          title="Welcome! Let's Get Started"
          action={
            <Link to="/retailer/kyc">
              <Button size="sm" icon={<ArrowRight size={14} />} iconPosition="right">
                Start Onboarding
              </Button>
            </Link>
          }
        >
          To access credit facilities and start receiving invoices from suppliers, you need to complete your business onboarding first.
        </Alert>
      )}

      {!needsOnboarding && stats.kycStatus !== 'approved' && (
        <Alert
          variant="warning"
          title="Complete Your KYC"
          action={
            <Link to="/retailer/kyc">
              <Button size="sm" variant="outline" icon={<ArrowRight size={14} />} iconPosition="right">
                Complete KYC
              </Button>
            </Link>
          }
        >
          Your KYC verification is <span className="font-semibold">{stats.kycStatus}</span>. Complete it to access credit facilities.
        </Alert>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatsCard
          title="Credit Limit"
          value={formatCurrency(stats.creditLimit)}
          icon={CreditCard}
          color="orange"
        />
        <StatsCard
          title="Available Credit"
          value={formatCurrency(stats.availableCredit)}
          icon={TrendingUp}
          color="green"
        />
        <StatsCard
          title="Active Invoices"
          value={stats.activeInvoices}
          icon={FileText}
          color="blue"
        />
        <StatsCard
          title="Total Due"
          value={formatCurrency(stats.totalDue)}
          icon={Clock}
          color="purple"
        />
      </div>

      {stats.overdueInvoices > 0 && (
        <Alert
          variant="error"
          title="Overdue Invoices"
          action={
            <Link to="/retailer/payments">
              <Button size="sm" variant="danger" icon={<ArrowRight size={14} />} iconPosition="right">
                Make Payment
              </Button>
            </Link>
          }
        >
          You have <span className="font-semibold">{stats.overdueInvoices}</span> overdue invoice(s). Please make payments to avoid default.
        </Alert>
      )}

      <Card padding={false}>
        <CardHeader
          action={
            <Link to="/retailer/invoices" className="text-sm text-orange-500 hover:text-orange-600 font-semibold flex items-center gap-1">
              View All
              <ArrowRight size={14} />
            </Link>
          }
        >
          <CardTitle>Recent Invoices</CardTitle>
        </CardHeader>
        <CardContent noPadding>
          {recentInvoices.length === 0 ? (
            <EmptyState
              icon="invoice"
              title="No invoices yet"
              description="Your invoices from suppliers will appear here."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow hoverable={false}>
                  <TableHead>Invoice #</TableHead>
                  <TableHead>Supplier</TableHead>
                  <TableHead>Amount</TableHead>
                  <TableHead>Due Date</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recentInvoices.map((invoice) => (
                  <TableRow key={invoice.id}>
                    <TableCell highlight>{invoice.invoice_number}</TableCell>
                    <TableCell>{invoice.supplier_name || 'Supplier'}</TableCell>
                    <TableCell highlight>{formatCurrency(invoice.total_amount)}</TableCell>
                    <TableCell>
                      {new Date(invoice.due_date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={invoice.status} />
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
