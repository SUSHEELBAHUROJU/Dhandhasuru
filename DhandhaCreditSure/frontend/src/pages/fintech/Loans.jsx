import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import Button from '../../components/Button';
import StatusBadge from '../../components/StatusBadge';
import { loansApi } from '../../api/client';
import { CreditCard, CheckCircle2, XCircle, Eye } from 'lucide-react';

export default function FintechLoans() {
  const [loans, setLoans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedLoan, setSelectedLoan] = useState(null);
  const [processing, setProcessing] = useState(false);
  const [filter, setFilter] = useState('all');

  useEffect(() => {
    loadLoans();
  }, []);

  const loadLoans = async () => {
    try {
      const response = await loansApi.getAll();
      setLoans(Array.isArray(response.data) ? response.data : []);
    } catch (error) {
      console.error('Error loading loans:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleApprove = async (loanId) => {
    setProcessing(true);
    try {
      await loansApi.approveLoan(loanId);
      await loadLoans();
      setSelectedLoan(null);
    } catch (error) {
      console.error('Error approving loan:', error);
    } finally {
      setProcessing(false);
    }
  };

  const handleReject = async (loanId, reason) => {
    setProcessing(true);
    try {
      await loansApi.rejectLoan(loanId, reason || 'Does not meet criteria');
      await loadLoans();
      setSelectedLoan(null);
    } catch (error) {
      console.error('Error rejecting loan:', error);
    } finally {
      setProcessing(false);
    }
  };

  const filteredLoans = loans.filter(loan => {
    if (filter === 'all') return true;
    return loan.status === filter;
  });

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0,
    }).format(amount);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Loan Requests</h1>
          <p className="text-gray-600 mt-1">Review and manage loan applications</p>
        </div>
        <div className="flex gap-2">
          {['all', 'pending', 'active', 'completed'].map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-4 py-2 rounded-lg text-sm font-medium capitalize transition-colors ${
                filter === f
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              }`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      {filteredLoans.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <CreditCard className="mx-auto text-gray-400" size={48} />
            <h3 className="mt-4 text-lg font-medium text-gray-900">No Loans Found</h3>
            <p className="text-gray-600 mt-2">
              {filter === 'all' 
                ? 'No loan requests have been made yet.'
                : `No ${filter} loans at the moment.`}
            </p>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardContent className="p-0">
            <table className="w-full">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Loan ID</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Retailer</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Principal</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Interest Rate</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Tenure</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {filteredLoans.map((loan) => (
                  <tr key={loan.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 text-sm font-medium text-gray-900">LN-{loan.id}</td>
                    <td className="px-6 py-4 text-sm text-gray-600">{loan.retailer_name || `Retailer #${loan.retailer_id}`}</td>
                    <td className="px-6 py-4 text-sm text-gray-900">{formatCurrency(loan.principal_amount)}</td>
                    <td className="px-6 py-4 text-sm text-gray-600">{loan.interest_rate || 18}% p.a.</td>
                    <td className="px-6 py-4 text-sm text-gray-600">{loan.tenure_months || 6} months</td>
                    <td className="px-6 py-4">
                      <StatusBadge status={loan.status} />
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => setSelectedLoan(loan)}
                          className="text-blue-600 hover:text-blue-700"
                        >
                          <Eye size={18} />
                        </button>
                        {loan.status === 'pending' && (
                          <>
                            <button
                              onClick={() => handleApprove(loan.id)}
                              className="text-green-600 hover:text-green-700"
                            >
                              <CheckCircle2 size={18} />
                            </button>
                            <button
                              onClick={() => handleReject(loan.id)}
                              className="text-red-600 hover:text-red-700"
                            >
                              <XCircle size={18} />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {selectedLoan && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <Card className="max-w-lg w-full">
            <CardHeader>
              <CardTitle>Loan Details - LN-{selectedLoan.id}</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-sm text-gray-500">Retailer</p>
                    <p className="font-medium">{selectedLoan.retailer_name || `Retailer #${selectedLoan.retailer_id}`}</p>
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Status</p>
                    <StatusBadge status={selectedLoan.status} />
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Principal Amount</p>
                    <p className="font-medium text-lg">{formatCurrency(selectedLoan.principal_amount)}</p>
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Interest Rate</p>
                    <p className="font-medium">{selectedLoan.interest_rate || 18}% p.a.</p>
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Tenure</p>
                    <p className="font-medium">{selectedLoan.tenure_months || 6} months</p>
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">EMI Amount</p>
                    <p className="font-medium">{formatCurrency(selectedLoan.emi_amount || selectedLoan.principal_amount / 6)}</p>
                  </div>
                </div>

                <div className="flex gap-3 pt-4">
                  <Button variant="outline" className="flex-1" onClick={() => setSelectedLoan(null)}>
                    Close
                  </Button>
                  {selectedLoan.status === 'pending' && (
                    <>
                      <Button 
                        variant="danger" 
                        className="flex-1"
                        loading={processing}
                        onClick={() => handleReject(selectedLoan.id)}
                      >
                        Reject
                      </Button>
                      <Button 
                        variant="success" 
                        className="flex-1"
                        loading={processing}
                        onClick={() => handleApprove(selectedLoan.id)}
                      >
                        Approve
                      </Button>
                    </>
                  )}
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
