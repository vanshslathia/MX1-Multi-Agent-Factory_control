import { useEffect, useState } from 'react';
import { Activity, Database, ExternalLink, RotateCcw } from 'lucide-react';
import { api } from '../services/api';
import type { Ai4iCheck, Ai4iEvidence, Ai4iSensors, SensorValue } from '../types/mx1';

const labels: Record<SensorValue, [string, string]> = {
  air_temp_k: ['Air temp', 'K'], process_temp_k: ['Process temp', 'K'],
  rotational_speed_rpm: ['Speed', 'rpm'], torque_nm: ['Torque', 'Nm'],
  tool_wear_min: ['Tool wear', 'min'], temp_delta_k: ['Temperature gap', 'K'],
  power_watts: ['Power', 'W'], wear_torque: ['Wear × torque', 'min·Nm'],
};
const sensors: (keyof Ai4iSensors)[] = ['air_temp_k', 'process_temp_k', 'rotational_speed_rpm', 'torque_nm', 'tool_wear_min'];
const sampleLabels: Record<string, string> = {
  normal: 'Normal reading', detected: 'Detected failure', missed: 'Missed failure', false_alarm: 'False alarm',
};
const modes: Record<string, string> = {
  TWF: 'Tool wear', PWF: 'Power', OSF: 'Overstrain', HDF: 'Heat dissipation', RNF: 'Random',
};
const num = (n: number) => n.toLocaleString('en-US', {maximumFractionDigits: 2});
const pct = (n: number) => (100 * n).toFixed(1) + '%';
const verdict = {
  review: ['Inspect reading', 'text-rose-200 bg-rose-400/10 border-rose-400/30'],
  no_flag: ['No model alert', 'text-teal-200 bg-teal-400/10 border-teal-400/30'],
  outside: ['Outside training range', 'text-amber-200 bg-amber-400/10 border-amber-400/30'],
};

export function ModelBadge({ check }: { check: Ai4iCheck }) {
  const [label, style] = verdict[check.status];
  return <span className={'inline-block rounded-md border px-2 py-1 text-[11px] font-medium ' + style}>
    AI4I · {label}
  </span>;
}

function Path({check}: {check: Ai4iCheck}) {
  return <details className="text-xs">
    <summary className="cursor-pointer text-cyan-300 py-1">How the tree decided</summary>
    <ol className="mt-1 space-y-1 text-slate-300">
      {check.path.map(({feature, value, operator, threshold}, i) =>
        <li key={i} className="flex gap-3 items-baseline">
          <span className="text-slate-500 font-mono">{i+1}</span>
          <span>{labels[feature][0]}</span>
          <span className="ml-auto tabular-nums">{num(value)} {operator === '<=' ? '≤' : '>'} {num(threshold)} {labels[feature][1]}</span>
        </li>)}
    </ol>
    <p className="text-slate-400 mt-2">An alert requires more than half the training rows in this branch to carry a failure label. Displayed values are rounded.</p>
  </details>;
}

export function ModelSummary({check}: {check: Ai4iCheck}) {
  return <div className="space-y-2 text-xs">
    <ModelBadge check={check}/>
    {check.status === 'outside' ?
      <p className="text-amber-200">Verify {check.outside.map(k => labels[k][0].toLowerCase()).join(', ')}. The model abstained.</p> :
      <>
        <p className="text-slate-300"><b className="text-slate-100">{num(check.failures)} of {num(check.samples)}</b> training rows in the same branch recorded a failure.</p>
        <Path check={check}/>
      </>}
  </div>;
}

type Source = {id: string; reading: Ai4iSensors; check?: Ai4iCheck};
type Edits = Partial<Record<keyof Ai4iSensors, string>>;

export function MaintenanceModel({machines, draft = false}: {machines: Source[]; draft?: boolean}) {
  const [data, setData] = useState<Ai4iEvidence>();
  const [failed, setFailed] = useState(false);
  const [machineId, selectMachine] = useState('M2');
  const [sample, selectSample] = useState('');
  const [edits, setEdits] = useState<Edits | null>(null);
  const [result, setResult] = useState<{key: string; check?: Ai4iCheck}>();
  useEffect(() => {
    let active = true;
    api.ai4iEvidence().then(r => { if (active) setData(r); }).catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, []);
  const machine = machines.find(m => m.id === machineId) || machines[0];
  const example = sample ? data?.examples[sample] : undefined;
  const source = example?.reading ?? machine?.reading;
  const values = sensors.map(k => edits?.[k] ?? String(source?.[k] ?? ''));
  const valid = values.every(v => v !== '' && Number.isFinite(+v) && +v >= 0);
  const current = !example && !edits ? machine?.check : undefined;
  const key = current || !valid ? '' : JSON.stringify(Object.fromEntries(sensors.map((k, i) => [k, +values[i]])));
  useEffect(() => {
    if (!key) return;
    let active = true;
    const timer = window.setTimeout(() => {
      api.checkSensors(JSON.parse(key)).then(check => {
        if (active) setResult({key, check});
      }).catch(() => { if (active) setResult({key}); });
    }, 200);
    return () => { active = false; clearTimeout(timer); };
  }, [key]);
  const check = current ?? (key === result?.key ? result.check : undefined);
  if (failed) return <p role="alert" className="text-amber-200 text-sm">AI4I evidence unavailable. Reload to retry.</p>;
  if (!data || !machine) return <p className="text-slate-400 text-sm">Loading the AI4I model…</p>;
  const r = data.report, s = r.screen;
  const choose = (id: string, exampleKey = '') => {
    selectMachine(id); selectSample(exampleKey); setEdits(null);
  };
  const button = (active: boolean) => 'rounded-md px-3 py-2 border transition-colors ' + (active
    ? 'border-cyan-400/50 text-cyan-200 bg-cyan-400/10'
    : 'border-slate-700 text-slate-300 bg-slate-950/50 hover:border-slate-500');
  return <section aria-label="AI4I maintenance model" className="bg-slate-900 border border-slate-800 rounded-xl p-4 sm:p-5 text-xs space-y-4">
    <div className="flex justify-between items-center flex-wrap gap-3">
      <div>
        <h2 className="text-base font-bold text-slate-100 flex gap-2 items-center"><Activity className="text-cyan-400" size={19}/> AI4I maintenance check</h2>
        <p className="text-slate-400 mt-1">Check current sensor patterns. Example readings and edits here leave your factory unchanged.</p>
      </div>
      <a href="https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset" target="_blank" rel="noreferrer"
        className="inline-flex gap-2 items-center text-cyan-300 hover:underline"><Database size={14}/> UCI AI4I 2020 <ExternalLink size={13}/></a>
    </div>
    <div className="grid xl:grid-cols-[1.4fr_1fr] gap-4">
      <div className="space-y-4 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-slate-400 mr-1">{draft ? 'Draft settings' : 'Digital twin'}</span>
          {machines.map(m => <button type="button" key={m.id} onClick={() => choose(m.id)}
            aria-pressed={!sample && m.id === machine.id} className={button(!sample && m.id === machine.id)}>{m.id}</button>)}
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {sensors.map((k,i) => <label key={k} className="text-slate-400 text-[11px]">
            {labels[k][0]} · {labels[k][1]}
            <input type="number" step="any" min="0" value={values[i]} aria-label={'Test ' + labels[k][0]}
              className="mt-1.5 w-full rounded-md bg-slate-950 border border-slate-700 text-slate-100 py-2 px-2 text-sm tabular-nums"
              onChange={e => setEdits({...(edits ?? Object.fromEntries(sensors.map((sensor,j) => [sensor,values[j]]))), [k]: e.target.value})}/>
          </label>)}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-slate-400 mr-1">Test cases</span>
          {Object.keys(data.examples).map(k => <button type="button" key={k} onClick={() => choose(machine.id,k)}
            className={button(k === sample)} aria-pressed={k === sample}>{sampleLabels[k]}</button>)}
        </div>
        {(edits || example) && <div className="flex flex-wrap items-center gap-3">
          <button type="button" className="inline-flex gap-1.5 items-center text-cyan-300 hover:underline" onClick={() => choose(machine.id)}>
            <RotateCcw size={13}/> Back to {machine.id}
          </button>
          {edits && <span className="text-amber-200">What-if reading · changes stay in this panel</span>}
        </div>}
      </div>
      <div className="rounded-lg bg-slate-950 border border-slate-800 p-4 space-y-2.5 min-w-0" aria-live="polite">
        <div className="flex flex-wrap justify-between items-center gap-2">
          <span className="text-slate-300 font-medium">{edits ? 'What-if result' : example ? 'UCI row ' + example.udi : machine.id + (draft ? ' · Draft' : ' · Simulator')}</span>
          {example && !edits && <span className="text-slate-300">Recorded · {example.failure ? 'Failure' : 'No failure'}{example.modes.map(m => ' · ' + modes[m])}</span>}
        </div>
        {check ? <>
          <ModelSummary check={check}/>
          {check.status === 'outside' && check.outside.map(k =>
            <p key={k} className="text-slate-400">{labels[k][0]} training range · {data.ranges[k].map(num).join(' – ')} {labels[k][1]}</p>)}
          <div className="flex flex-wrap gap-x-5 gap-y-1 text-slate-400 tabular-nums border-t border-slate-800 pt-2">
            <span>Power · {num(check.features.power_watts)} W</span>
            <span>Thermal gap · {num(check.features.temp_delta_k)} K</span>
            <span>Wear × torque · {num(check.features.wear_torque)}</span>
          </div>
        </> : <p className="text-slate-400">{!valid || key === result?.key ? 'Check the sensor values and try again.' : 'Checking reading…'}</p>}
      </div>
    </div>
    <div className="border-t border-slate-800 pt-4 grid sm:grid-cols-2 xl:grid-cols-4 gap-3">
      {[
        ['Decision tree', num(r.train) + ' training rows', num(r.test) + ' separate test rows'],
        ['Failures detected', s.tp + ' of ' + r.test_failures, pct(s.recall) + ' recall'],
        ['Correct alerts', s.tp + ' of ' + (s.tp + s.fp), pct(s.precision) + ' precision'],
        ['Review limits', s.fn + ' failures unflagged', s.fp + ' false alarms'],
      ].map(([title,val,caption]) => <div key={title} className="border-l-2 border-slate-700 pl-3">
        <div className="text-slate-400">{title}</div>
        <div className="text-base text-slate-100 font-semibold my-0.5 tabular-nums">{val}</div>
        <div className="text-slate-400">{caption}</div>
      </div>)}
    </div>
    <details className="text-slate-400 leading-relaxed">
      <summary className="cursor-pointer text-cyan-300">Data, testing and limitations</summary>
      <p className="mt-2">UCI AI4I 2020 contains {num(r.rows)} synthetic readings with {r.failures} machine failures. {r.split} The model learns from five sensor values, the temperature gap, power and wear × torque. IDs and failure labels are excluded from inputs.</p>
      <p className="mt-1">The model abstained on {r.outside} test rows outside the training ranges, including {r.outside_failures} failures counted as unflagged. An alert suggests an inspection. It cannot predict hours until failure or authorize machine actions. MX1 uses separate simulator rules for safety and maintenance.</p>
    </details>
  </section>;
}
