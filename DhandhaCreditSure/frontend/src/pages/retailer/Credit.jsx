import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import { creditApi } from '../../api/client';
import { CreditCard, TrendingUp, AlertCircle, CheckCircle2 } from 'lucide-react';

export default function RetailerCredit() {
  const [creditInfo, setCreditInfo] = useState({
    score: 0,
    limit: 0,
    utilized: 0,
    available: 0,
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadCreditInfo();
  }, []);

  const loadCreditInfo = async () => {
    try {
      const response = await creditApi.getMyLimit();
      const data = response.data;
      
      setCreditInfo({
        score: data.credit_score || 0,
        limit: data.limit_total || 0,
        utilized: data.limit_utilized || 0,
        available: data.limit_available || 0,
      });
    } catch (error) {
      if (error.response?.status === 404) {
        setCreditInfo({
          score: 0,
          limit: 0,
          utilized: 0,
          available: 0,
        });
      } else {
        console.error('Error loading credit info:', error);
      }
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

  const getScoreColor = (score) => {
    if (score >= 750) return 'text-green-600';
    if (score >= 650) return 'text-yellow-600';
    return 'text-red-600';
  };

  const getScoreLabel = (score) => {
    if (score >= 750) return 'Excellent';
    if (score >= 700) return 'Good';
    if (score >= 650) return 'Fair';
    return 'Poor';
  };

  const utilizationPercent = creditInfo.limit > 0 
    ? Math.round((creditInfo.utilized / creditInfo.limit) * 100) 
    : 0;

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
        <h1 className="text-2xl font-bold text-gray-900">Credit Overview</h1>
        <p className="text-gray-600 mt-1">View your credit score and available limit</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <TrendingUp size={20} />
              Credit Score
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-center py-6">
              <div className="relative inline-flex items-center justify-center">
                <svg className="w-32 h-32 transform -rotate-90">
                  <circle
                    cx="64"
                    cy="64"
                    r="56"
                    stroke="#e5e7eb"
                    strokeWidth="8"
                    fill="none"
                  />
                  <circle
                    cx="64"
                    cy="64"
                    r="56"
                    stroke={creditInfo.score >= 750 ? '#22c55e' : creditInfo.score >= 650 ? '#eab308' : '#ef4444'}
                    strokeWidth="8"
                    fill="none"
                    strokeDasharray={`${(creditInfo.score / 900) * 351.86} 351.86`}
                    strokeLinecap="round"
                  />
                </svg>
                <div className="absolute">
                  <p className={`text-4xl font-bold ${getScoreColor(creditInfo.score)}`}>
                    {creditInfo.score}
                  </p>
                  <p className="text-sm text-gray-500">out of 900</p>
                </div>
              </div>
              <p className={`mt-4 text-lg font-medium ${getScoreColor(creditInfo.score)}`}>
                {getScoreLabel(creditInfo.score)}
              </p>
            </div>

            <div className="mt-4 p-4 bg-gray-50 rounded-lg">
              <p className="text-sm text-gray-600">
                Your credit score is calculated based on your payment history, 
                business vintage, and transaction patterns.
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <CreditCard size={20} />
              Credit Limit
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-6">
              <div className="text-center py-4">
                <p className="text-sm text-gray-500">Available Credit</p>
                <p className="text-4xl font-bold text-green-600 mt-1">
                  {formatCurrency(creditInfo.available)}
                </p>
              </div>

              <div>
                <div className="flex justify-between text-sm mb-2">
                  <span className="text-gray-600">Utilized</span>
                  <span className="font-medium">{utilizationPercent}%</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-3">
                  <div
                    className={`h-3 rounded-full transition-all ${
                      utilizationPercent > 80 ? 'bg-red-500' :
                      utilizationPercent > 50 ? 'bg-yellow-500' : 'bg-green-500'
                    }`}
                    style={{ width: `${utilizationPercent}%` }}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 pt-4 border-t">
                <div className="text-center">
                  <p className="text-sm text-gray-500">Total Limit</p>
                  <p className="text-lg font-semibold text-gray-900">
                    {formatCurrency(creditInfo.limit)}
                  </p>
                </div>
                <div className="text-center">
                  <p className="text-sm text-gray-500">Utilized</p>
                  <p className="text-lg font-semibold text-gray-900">
                    {formatCurrency(creditInfo.utilized)}
                  </p>
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Credit Tips</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="flex items-start gap-3 p-4 bg-green-50 rounded-lg">
              <CheckCircle2 className="text-green-600 mt-0.5" size={20} />
              <div>
                <p className="font-medium text-green-900">Pay On Time</p>
                <p className="text-sm text-green-700 mt-1">
                  Timely payments improve your credit score and unlock higher limits.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3 p-4 bg-blue-50 rounded-lg">
              <CheckCircle2 className="text-blue-600 mt-0.5" size={20} />
              <div>
                <p className="font-medium text-blue-900">Keep Utilization Low</p>
                <p className="text-sm text-blue-700 mt-1">
                  Using less than 50% of your limit shows responsible credit management.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3 p-4 bg-purple-50 rounded-lg">
              <CheckCircle2 className="text-purple-600 mt-0.5" size={20} />
              <div>
                <p className="font-medium text-purple-900">Complete KYC</p>
                <p className="text-sm text-purple-700 mt-1">
                  Verified businesses get access to higher credit limits.
                </p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
