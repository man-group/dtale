import { aggCallCode, aggParamCode } from '../../popups/analysis/filters/Constants';
import { buildCode as expanding } from '../../popups/create/CreateExpanding';
import { ValueConfigType } from '../../popups/replacement/CreateReplacementState';
import { buildCode as value } from '../../popups/replacement/Value';
import { buildCode as timeseries } from '../../popups/timeseries/BaseInputs';

const MAD = 'lambda s: (s - s.mean()).abs().mean()';

describe('aggregation code in popup previews', () => {
  it('spells out mean absolute deviation, which pandas 2 removed', () => {
    expect(aggParamCode('mad')).toBe(MAD);
    expect(aggParamCode('sum')).toBe("'sum'");
    expect(aggCallCode('mad')).toBe(`.agg(${MAD})`);
    expect(aggCallCode('sum')).toBe('.sum()');
  });

  it('replaces a value with an aggregation', () => {
    const agg = (replace: string): any => value('a', 'int', [{ type: ValueConfigType.AGG, value: 1, replace }]);
    expect(agg('mad')).toContain(`\t1: df['a'].pipe(${MAD}),`);
    expect(agg('max')).toContain("\t1: getattr(df['a'], 'max')(),");
  });

  it('aggregates a time series', () => {
    expect(timeseries({ index: 'd', col: 'a', agg: 'mad' })).toBe(`s = df.groupby('d')['a'].agg(${MAD})`);
    expect(timeseries({ index: 'd', col: 'a', agg: 'sum' })).toBe("s = df.groupby('d')['a'].sum()");
  });

  it('expands over one period by default', () => {
    expect(expanding({ col: 'a', agg: 'sum' } as any)).toBe("df['a'].expanding(1).sum()");
  });
});
