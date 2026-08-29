import React from 'react';
import { CheckCircle, Circle, ArrowRight } from 'lucide-react';

export default function WorkflowStepper({ steps, currentStepIndex }) {
  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-4 flex items-center justify-between shadow-xl mb-6 overflow-x-auto">
      {steps.map((step, idx) => {
        const isCompleted = idx < currentStepIndex;
        const isCurrent = idx === currentStepIndex;
        const isUpcoming = idx > currentStepIndex;

        return (
          <React.Fragment key={step.id}>
            <div className={`flex flex-col items-center min-w-[80px] ${
              isCurrent ? 'opacity-100' : isCompleted ? 'opacity-70' : 'opacity-40'
            }`}>
              <div className="mb-2">
                {isCompleted ? (
                  <CheckCircle className="w-6 h-6 text-emerald-400" />
                ) : isCurrent ? (
                  <div className="w-6 h-6 rounded-full bg-indigo-500 flex items-center justify-center ring-4 ring-indigo-500/20">
                    <span className="w-2 h-2 rounded-full bg-white"></span>
                  </div>
                ) : (
                  <Circle className="w-6 h-6 text-slate-500" />
                )}
              </div>
              <span className={`text-xs font-bold uppercase tracking-wider ${
                isCurrent ? 'text-indigo-300' : isCompleted ? 'text-slate-300' : 'text-slate-500'
              }`}>
                {step.label}
              </span>
            </div>
            
            {idx < steps.length - 1 && (
              <div className="flex-1 mx-4 min-w-[30px] flex items-center justify-center text-slate-600">
                <div className={`h-px w-full ${isCompleted ? 'bg-emerald-500/30' : 'bg-slate-700'}`}></div>
                <ArrowRight className={`w-4 h-4 ml-2 flex-shrink-0 ${isCompleted ? 'text-emerald-500/50' : 'text-slate-700'}`} />
              </div>
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
}
