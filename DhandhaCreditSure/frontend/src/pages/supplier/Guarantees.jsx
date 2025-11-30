import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import Button from '../../components/Button';
import StatusBadge from '../../components/StatusBadge';
import { guaranteeApi } from '../../api/client';
import { Shield, AlertTriangle, CheckCircle2, Clock } from 'lucide-react';

export default function SupplierGuarantees() {
  const [guarantees, setGuarantees] = useState([]);
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({
    active: 0,
    totalCovered: 0,
    triggered: 0,
  });

  useEffect(() => {
    loadGuarantees();
  }, []);

  const loadGuarantees = async () => {
    try {
      const response = await guaranteeApi.getActiveGuarantees();
      const data = Array.isArray(response.data) ? response.data : [];
      setGuarantees(data);
      
      setStats({
        active: data.filter(g => g.status === 'active').length,
        totalCovered: data.reduce((sum, g) => sum + (g.guaranteed_amount || 0), 0),
        triggered: data.filter(g => g.status === 'triggered').length,
      });
    } catch (error) {
      console.error('Error loading guarantees:', error);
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

  const getStatusIcon = (status) => {
    switch (status) {
      case 'active':
        return <CheckCircle2 className="text-green-600" size={20} />;
      case 'triggered':
        return <AlertTriangle className="text-red-600" size={20} />;
      default:
        return <Clock className="text-yellow-600" size={20} />;
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-green-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Payment Guarantees</h1>
        <p className="text-gray-600 mt-1">View your active payment guarantees from the platform</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card>
          <CardContent className="py-5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-500">Active Guarantees</p>
                <p className="text-2xl font-bold text-green-600 mt-1">{stats.active}</p>
              </div>
              <div className="w-12 h-12 bg-green-100 rounded-xl flex items-center justify-center">
                <Shield className="text-green-600" size={24} />
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="py-5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-500">Total Covered</p>
                <p className="text-2xl font-bold text-gray-900 mt-1">{formatCurrency(stats.totalCovered)}</p>
              </div>
              <div className="w-12 h-12 bg-purple-100 rounded-xl flex items-center justify-center">
                <CheckCircle2 className="text-purple-600" size={24} />
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="py-5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-500">Triggered</p>
                <p className="text-2xl font-bold text-red-600 mt-1">{stats.triggered}</p>
              </div>
              <div className="w-12 h-12 bg-red-100 rounded-xl flex items-center justify-center">
                <AlertTriangle className="text-red-600" size={24} />
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {guarantees.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <Shield className="mx-auto text-gray-400" size={48} />
            <h3 className="mt-4 text-lg font-medium text-gray-900">No Active Guarantees</h3>
            <p className="text-gray-600 mt-2">
              Activate guarantees on your invoices to protect against retailer defaults.
            </p>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardContent className="p-0">
            <table className="w-full">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Invoice</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Retailer</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Guaranteed Amount</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Coverage</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Due Date</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {guarantees.map((guarantee) => (
                  <tr key={guarantee.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 text-sm font-medium text-gray-900">
                      {guarantee.invoice_number || `INV-${guarantee.invoice_id}`}
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-600">
                      {guarantee.retailer_name || `Retailer #${guarantee.retailer_id}`}
                    </td>
                    <td className="px-6 py-4 text-sm font-medium text-gray-900">
                      {formatCurrency(guarantee.guaranteed_amount)}
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-600">
                      {guarantee.coverage_percent || 100}%
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-600">
                      {guarantee.due_date 
                        ? new Date(guarantee.due_date).toLocaleDateString('en-IN')
                        : '-'}
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-2">
                        {getStatusIcon(guarantee.status)}
                        <StatusBadge status={guarantee.status} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>How Guarantees Work</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="text-center">
              <div className="w-12 h-12 bg-green-100 rounded-full flex items-center justify-center mx-auto">
                <span className="text-green-600 font-bold">1</span>
              </div>
              <h4 className="font-medium text-gray-900 mt-3">Activate Guarantee</h4>
              <p className="text-sm text-gray-600 mt-1">
                Request platform guarantee when creating an invoice for a credit sale.
              </p>
            </div>
            <div className="text-center">
              <div className="w-12 h-12 bg-blue-100 rounded-full flex items-center justify-center mx-auto">
                <span className="text-blue-600 font-bold">2</span>
              </div>
              <h4 className="font-medium text-gray-900 mt-3">Protected Sale</h4>
              <p className="text-sm text-gray-600 mt-1">
                Sell on credit with confidence. The platform guarantees payment.
              </p>
            </div>
            <div className="text-center">
              <div className="w-12 h-12 bg-purple-100 rounded-full flex items-center justify-center mx-auto">
                <span className="text-purple-600 font-bold">3</span>
              </div>
              <h4 className="font-medium text-gray-900 mt-3">Guaranteed Payout</h4>
              <p className="text-sm text-gray-600 mt-1">
                If retailer defaults, receive payout from platform within 48 hours.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
