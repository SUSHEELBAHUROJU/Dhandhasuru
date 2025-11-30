import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import { PageHeader } from '../../components/Layout';
import StatusBadge from '../../components/StatusBadge';
import StatsCard from '../../components/StatsCard';
import Button from '../../components/Button';
import Alert from '../../components/Alert';
import EmptyState from '../../components/EmptyState';
import { PageLoader } from '../../components/LoadingState';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '../../components/Table';
import { invoiceApi, guaranteeApi } from '../../api/client';
import { FileText, Shield, Wallet, TrendingUp, Plus, ArrowRight, AlertCircle } from 'lucide-react';

export default function SupplierDashboard() {
  const [stats, setStats] = useState({
    totalInvoices: 0,
    activeGuarantees: 0,
    pendingPayouts: 0,
    totalReceivables: 0,
  });
  const [recentInvoices, setRecentInvoices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [needsOnboarding, setNeedsOnboarding] = useState(false);

  useEffect(() => {
    loadDashboardData();
  }, []);

  const loadDashboardData = async () => {
    try {
      const [invoicesRes, guaranteesRes] = await Promise.allSettled([
        invoiceApi.getAll(),
        guaranteeApi.getActiveGuarantees(),
      ]);

      const newStats = { ...stats };
      
      if (invoicesRes.status === 'fulfilled' && invoicesRes.value.data) {
        const invoices = Array.isArray(invoicesRes.value.data) ? invoicesRes.value.data : [];
        newStats.totalInvoices = invoices.length;
        newStats.totalReceivables = invoices
          .filter(i => i.status !== 'paid')
          .reduce((sum, i) => sum + (i.total_amount || 0), 0);
        setRecentInvoices(invoices.slice(0, 5));
      } else if (invoicesRes.status === 'rejected' && invoicesRes.reason?.response?.status === 404) {
        setNeedsOnboarding(true);
      }
      
      if (guaranteesRes.status === 'fulfilled') {
        newStats.activeGuarantees = guaranteesRes.value.data?.length || 0;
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
    return <PageLoader text="Loading supplier dashboard..." color="green" />;
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        title="Supplier Dashboard"
        description="Manage your invoices and guarantees"
        action={
          <Link to="/supplier/invoices/new">
            <Button size="md" icon={<Plus size={18} />} variant="success">
              Create Invoice
            </Button>
          </Link>
        }
      />

      {needsOnboarding && (
        <Alert
          variant="success"
          title="Complete Your Supplier Profile"
          action={
            <Link to="/supplier/kyc">
              <Button size="sm" variant="success" icon={<ArrowRight size={14} />} iconPosition="right">
                Start Onboarding
              </Button>
            </Link>
          }
        >
          To create invoices and use platform guarantees, you need to complete your supplier onboarding and KYC verification first.
        </Alert>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatsCard
          title="Total Invoices"
          value={stats.totalInvoices}
          icon={FileText}
          color="green"
        />
        <StatsCard
          title="Active Guarantees"
          value={stats.activeGuarantees}
          icon={Shield}
          color="purple"
        />
        <StatsCard
          title="Pending Payouts"
          value={formatCurrency(stats.pendingPayouts)}
          icon={Wallet}
          color="blue"
        />
        <StatsCard
          title="Total Receivables"
          value={formatCurrency(stats.totalReceivables)}
          icon={TrendingUp}
          color="orange"
        />
      </div>

      <Card padding={false}>
        <CardHeader
          action={
            <Link to="/supplier/invoices" className="text-sm text-emerald-500 hover:text-emerald-600 font-semibold flex items-center gap-1">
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
              description="Create your first invoice to start."
              action={
                <Link to="/supplier/invoices/new">
                  <Button size="sm" variant="success" icon={<Plus size={16} />}>
                    Create Invoice
                  </Button>
                </Link>
              }
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow hoverable={false}>
                  <TableHead>Invoice #</TableHead>
                  <TableHead>Retailer</TableHead>
                  <TableHead>Amount</TableHead>
                  <TableHead>Due Date</TableHead>
                  <TableHead>Guarantee</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recentInvoices.map((invoice) => (
                  <TableRow key={invoice.id}>
                    <TableCell highlight>{invoice.invoice_number}</TableCell>
                    <TableCell>{invoice.retailer_name || 'Retailer'}</TableCell>
                    <TableCell highlight>{formatCurrency(invoice.total_amount)}</TableCell>
                    <TableCell>
                      {new Date(invoice.due_date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={invoice.guarantee_status || 'pending'} />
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
