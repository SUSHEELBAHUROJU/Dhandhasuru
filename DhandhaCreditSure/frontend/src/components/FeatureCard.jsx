export default function FeatureCard({ 
  icon: Icon, 
  title, 
  description,
  className = ''
}) {
  return (
    <div className={`bg-white rounded-2xl p-6 shadow-card transition-all duration-300 hover:shadow-card-hover hover:-translate-y-1 ${className}`}>
      <div className="w-14 h-14 rounded-xl bg-gradient-to-br from-primary-100 to-primary-50 flex items-center justify-center mb-5">
        <Icon className="w-7 h-7 text-primary-500" />
      </div>
      <h3 className="text-lg font-bold text-neutral-heading mb-2">{title}</h3>
      <p className="text-sm text-neutral-body leading-relaxed">{description}</p>
    </div>
  );
}
