import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import Button from '../../components/Button';
import StatusBadge from '../../components/StatusBadge';
import { invoiceApi, paymentsApi } from '../../api/client';
import { FileText, Calendar, IndianRupee, AlertCircle } from 'lucide-react';

export default function RetailerInvoices() {
  const [invoices, setInvoices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedInvoice, setSelectedInvoice] = useState(null);
  const [paymentAmount, setPaymentAmount] = useState('');
  const [processingPayment, setProcessingPayment] = useState(false);

  useEffect(() => {
    loadInvoices();
  }, []);

  const loadInvoices = async () => {
    try {
      const response = await invoiceApi.getAll();
      setInvoices(Array.isArray(response.data) ? response.data : []);
    } catch (error) {
      if (error.response?.status !== 404) {
        console.error('Error loading invoices:', error);
      }
      setInvoices([]);
    } finally {
      setLoading(false);
    }
  };

  const handlePayment = async (invoice) => {
    if (!paymentAmount || parseFloat(paymentAmount) <= 0) return;
    
    setProcessingPayment(true);
    try {
      await invoiceApi.recordPayment(invoice.id, {
        amount: parseFloat(paymentAmount),
        payment_mode: 'bank_transfer',
      });
      await loadInvoices();
      setSelectedInvoice(null);
      setPaymentAmount('');
    } catch (error) {
      console.error('Payment failed:', error);
    } finally {
      setProcessingPayment(false);
    }
  };

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0,
    }).format(amount);
  };

  const formatDate = (date) => {
    return new Date(date).toLocaleDateString('en-IN', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-orange-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">My Invoices</h1>
        <p className="text-gray-600 mt-1">View and pay your invoices from suppliers</p>
      </div>

      {invoices.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <FileText className="mx-auto text-gray-400" size={48} />
            <h3 className="mt-4 text-lg font-medium text-gray-900">No Invoices Yet</h3>
            <p className="text-gray-600 mt-2">
              When suppliers create invoices for your purchases, they will appear here.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {invoices.map((invoice) => (
            <Card key={invoice.id}>
              <CardContent className="py-4">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                  <div className="flex items-start gap-4">
                    <div className="w-12 h-12 bg-gray-100 rounded-xl flex items-center justify-center">
                      <FileText className="text-gray-600" size={24} />
                    </div>
                    <div>
                      <h3 className="font-semibold text-gray-900">{invoice.invoice_number}</h3>
                      <p className="text-sm text-gray-600">{invoice.supplier_name || 'Supplier'}</p>
                      <div className="flex items-center gap-4 mt-2 text-sm text-gray-500">
                        <span className="flex items-center gap-1">
                          <Calendar size={14} />
                          Due: {formatDate(invoice.due_date)}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-4">
                    <div className="text-right">
                      <p className="text-xl font-bold text-gray-900">{formatCurrency(invoice.total_amount)}</p>
                      <StatusBadge status={invoice.status} />
                    </div>
                    
                    {['active', 'overdue'].includes(invoice.status) && (
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => {
                          setSelectedInvoice(invoice);
                          setPaymentAmount(invoice.total_amount.toString());
                        }}
                      >
                        Pay Now
                      </Button>
                    )}
                  </div>
                </div>

                {invoice.status === 'overdue' && (
                  <div className="mt-4 bg-red-50 rounded-lg p-3 flex items-start gap-2">
                    <AlertCircle className="text-red-600 mt-0.5" size={16} />
                    <p className="text-sm text-red-700">
                      This invoice is overdue. Please make payment immediately to avoid default penalties.
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {selectedInvoice && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <Card className="max-w-md w-full">
            <CardHeader>
              <CardTitle>Make Payment</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="bg-gray-50 rounded-lg p-4">
                  <p className="text-sm text-gray-600">Invoice</p>
                  <p className="font-semibold">{selectedInvoice.invoice_number}</p>
                  <p className="text-sm text-gray-600 mt-2">Amount Due</p>
                  <p className="text-xl font-bold text-gray-900">
                    {formatCurrency(selectedInvoice.total_amount)}
                  </p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Payment Amount
                  </label>
                  <div className="relative">
                    <span className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-500">₹</span>
                    <input
                      type="number"
                      value={paymentAmount}
                      onChange={(e) => setPaymentAmount(e.target.value)}
                      className="w-full pl-8 pr-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none"
                      max={selectedInvoice.total_amount}
                    />
                  </div>
                </div>

                <div className="flex gap-3">
                  <Button
                    variant="outline"
                    className="flex-1"
                    onClick={() => {
                      setSelectedInvoice(null);
                      setPaymentAmount('');
                    }}
                  >
                    Cancel
                  </Button>
                  <Button
                    className="flex-1"
                    loading={processingPayment}
                    onClick={() => handlePayment(selectedInvoice)}
                  >
                    Pay {formatCurrency(parseFloat(paymentAmount) || 0)}
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
