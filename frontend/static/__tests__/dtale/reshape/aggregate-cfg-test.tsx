import { buildCode, validateAggregateCfg } from '../../../popups/reshape/Aggregate';
import { AggregationOperationType, ReshapeAggregateConfig } from '../../../popups/reshape/ReshapeState';

describe('Aggregate config validation', () => {
  it('validates configuration', () => {
    const cfg: ReshapeAggregateConfig = { agg: { type: AggregationOperationType.FUNC }, dropna: true };
    expect(validateAggregateCfg(cfg)).toBe(
      'Missing an aggregation selection! Please click "+" button next to Agg input.',
    );
    cfg.index = ['x'];
    cfg.agg = { type: AggregationOperationType.COL, cols: {} };
    expect(validateAggregateCfg(cfg)).toBe(
      'Missing an aggregation selection! Please click "+" button next to Agg input.',
    );
    cfg.agg.cols = { col1: ['count'] };
    expect(validateAggregateCfg(cfg)).toBeUndefined();
  });

  const func = (name: string, cols?: string[]): ReshapeAggregateConfig => ({
    index: ['key'],
    dropna: true,
    agg: { type: AggregationOperationType.FUNC, func: name, cols },
  });
  const groupby = "df.groupby(['key'], dropna=True)";

  it('selects the columns to aggregate as a list', () => {
    expect(buildCode(func('sum', ['a', 'b']))).toStrictEqual([`${groupby}[['a', 'b']].sum()`]);
  });

  it('divides the counts by the number of rows', () => {
    expect(buildCode(func('count_pct'))).toStrictEqual([
      `counts = ${groupby}.size()`,
      "pd.DataFrame({'Count': counts, 'Percentage': (counts / len(df)) * 100})",
    ]);
  });

  it('quotes each aggregation by column once', () => {
    const cfg: ReshapeAggregateConfig = {
      dropna: true,
      agg: { type: AggregationOperationType.COL, cols: { a: ['sum', 'gmean'], b: ['str_joiner'] } },
    };
    expect(buildCode(cfg)).toStrictEqual([
      'from scipy.stats import gmean',
      `df.aggregate({'a': ['sum', gmean], 'b': ["|".join]})`,
    ]);
  });
});
