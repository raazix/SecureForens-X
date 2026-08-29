import React from 'react';

export default function EmptyState({ icon: Icon, title, message, actionLabel, onAction }) {
  return (
    <div className="flex flex-col items-center justify-center py-20 px-4 border border-dashed border-slate-700 rounded-2xl bg-slate-800/20 text-center">
      {Icon && <Icon className="w-12 h-12 text-slate-600 mb-4" />}
      <h3 className="text-xl font-bold text-white mb-2">{title}</h3>
      <p className="text-slate-400 mb-6 max-w-md">{message}</p>
      {actionLabel && onAction && (
        <button 
          onClick={onAction}
          className="bg-indigo-600 hover:bg-indigo-500 text-white font-bold py-2.5 px-6 rounded-lg transition-colors shadow-lg shadow-indigo-900/20"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}
