import { TFunction } from 'i18next';
import * as React from 'react';
import { WithTranslation, withTranslation } from 'react-i18next';

import { getDtype, isStringCol } from '../../dtale/gridUtils';
import { BaseOption } from '../../redux/state/AppState';
import { pyStr } from '../pyUtils';

import { CreateColumnCodeSnippet } from './CodeSnippet';
import ColumnSelect from './ColumnSelect';
import { BaseCreateComponentProps, CreateColumnType, CreateColumnUpdateState, ShiftConfig } from './CreateColumnState';
import { LabeledInput } from './LabeledInput';

export const validateShiftCfg = (t: TFunction, cfg: ShiftConfig): string | undefined => {
  if (!cfg.col) {
    return t('Please select a column!') ?? undefined;
  }
  return undefined;
};

/** The fill value as the backend converts it, it is always text if it comes from the popup */
const fillValueCode = ({ fillValue, dtype }: ShiftConfig): string | undefined => {
  if (fillValue === undefined) {
    return undefined;
  }
  if (isStringCol(dtype)) {
    return pyStr(fillValue);
  }
  const value = `${fillValue}`.trim();
  const lower = value.toLowerCase();
  if (['', 'nan', 'none'].includes(lower)) {
    return undefined;
  }
  if (dtype?.startsWith('bool')) {
    return { true: 'True', '1': 'True', false: 'False', '0': 'False' }[lower];
  }
  if (dtype?.startsWith('datetime')) {
    return `pd.Timestamp(${pyStr(value)})`;
  }
  return Number.isNaN(Number(value)) ? pyStr(value) : value;
};

export const buildCode = (cfg: ShiftConfig): CreateColumnCodeSnippet => {
  if (!cfg.col) {
    return undefined;
  }
  const fill = fillValueCode(cfg);
  const kwargs = fill === undefined ? '' : `, fill_value=${fill}`;
  return `df['${cfg.col}'].shift(${cfg.periods || 1}${kwargs})`;
};

const CreateShift: React.FC<BaseCreateComponentProps & WithTranslation> = ({
  namePopulated,
  columns,
  updateState,
  t,
}) => {
  const [col, setCol] = React.useState<BaseOption<string>>();
  const [periods, setPeriods] = React.useState(1);
  const [fillValue, setFillValue] = React.useState<string>();

  React.useEffect(() => {
    const cfg: ShiftConfig = { col: col?.value, periods, fillValue, dtype: getDtype(col?.value, columns) };
    const updatedState: CreateColumnUpdateState = { cfg: { type: CreateColumnType.SHIFT, cfg }, code: buildCode(cfg) };
    if (cfg.col && !namePopulated) {
      updatedState.name = `${cfg.col}_shift`;
    }
    updateState(updatedState);
  }, [col, periods, fillValue]);

  return (
    <React.Fragment>
      <ColumnSelect
        label={t('Col')}
        prop="col"
        parent={{ col }}
        updateState={(updates: { col?: BaseOption<string> }) => setCol(updates.col)}
        columns={columns}
      />
      <LabeledInput type="number" label={t('Periods')} value={periods} setter={(value) => setPeriods(Number(value))} />
      <LabeledInput label={t('Fill Value')} value={fillValue} setter={setFillValue} />
    </React.Fragment>
  );
};

export default withTranslation('builders')(CreateShift);
