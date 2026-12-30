import { buildCode } from '../../../popups/merge/MergeOutput';
import { Dataset, MergeConfig, MergeConfigType, StackConfig } from '../../../redux/state/MergeState';

describe('MergeOutput buildCode', () => {
  const dataset = (dataId: string, column: string): Dataset =>
    ({ dataId, columns: [{ name: column }], index: [{ name: 'key' }] }) as any as Dataset;

  it('merges each dataset after the second one', () => {
    const code = buildCode(
      MergeConfigType.MERGE,
      [dataset('1', 'a'), dataset('2', 'b'), dataset('3', 'c'), dataset('4', 'd')],
      { how: 'inner', sort: false, indicator: false } as any as MergeConfig,
      { ignoreIndex: false } as any as StackConfig,
      '',
    );
    expect(code.filter((line) => line.startsWith('final_df'))).toStrictEqual([
      "final_df = df1.merge(df2, how='inner', left_index=True, right_index=True)",
      "final_df = final_df.merge(df3, how='inner', left_index=True, right_index=True)",
      "final_df = final_df.merge(df4, how='inner', left_index=True, right_index=True)",
    ]);
  });
});
