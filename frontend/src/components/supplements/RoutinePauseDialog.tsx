import { useState } from 'react';
import { Button, FormField, Input, Modal, Select } from '../ui';
import { shiftCivilDate } from '../../lib/profileDate';

interface RoutinePauseDialogProps {
  itemName: string;
  todayDate: string;
  saving: boolean;
  error: string | null;
  onClose: () => void;
  onSave: (resumeOn: string | null) => void;
}

export function RoutinePauseDialog({ itemName, todayDate, saving, error, onClose, onSave }: RoutinePauseDialogProps) {
  const [mode, setMode] = useState<'manual' | 'date'>('manual');
  const [resumeOn, setResumeOn] = useState('');
  const earliestDate = shiftCivilDate(todayDate, 1);
  const validDate = mode === 'manual' || (resumeOn !== '' && resumeOn >= earliestDate);

  return (
    <Modal
      isOpen
      onClose={saving ? () => undefined : onClose}
      showCloseButton={!saving}
      title={`Pausar ${itemName}`}
      description="O item sai da contagem durante a pausa. Os registros anteriores ficam no histórico."
      size="sm"
    >
      <form className="space-y-4" onSubmit={(event) => {
        event.preventDefault();
        if (!saving && validDate) onSave(mode === 'manual' ? null : resumeOn);
      }}>
        <FormField id="routine-pause-mode" label="Quando retomar">
          <Select id="routine-pause-mode" value={mode} disabled={saving}
            onChange={(event) => setMode(event.target.value === 'date' ? 'date' : 'manual')}>
            <option value="manual">Quando eu retomar manualmente</option>
            <option value="date">Em uma data</option>
          </Select>
        </FormField>
        {mode === 'date' && (
          <FormField id="routine-resume-on" label="Data de retomada" helperText="Primeiro dia de volta à contagem da Rotina.">
            <Input id="routine-resume-on" type="date" min={earliestDate} value={resumeOn}
              required disabled={saving} onChange={(event) => setResumeOn(event.target.value)} />
          </FormField>
        )}
        {error && <p role="alert" className="text-sm text-rose-700 dark:text-rose-300">{error}</p>}
        <div className="flex flex-wrap justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose} disabled={saving}>Cancelar</Button>
          <Button type="submit" disabled={!validDate || saving} loading={saving}>Confirmar pausa</Button>
        </div>
      </form>
    </Modal>
  );
}
