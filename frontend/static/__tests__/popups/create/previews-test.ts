import { buildCleaningCode as cleaning } from '../../../popups/create/codeSnippets';
import { buildRandomCode as random } from '../../../popups/create/codeSnippets';
import { buildCode as bins } from '../../../popups/create/CreateBins';
import { CleanerType } from '../../../popups/create/CreateColumnState';
import { buildCode as concatenate } from '../../../popups/create/CreateConcatenate';
import { buildCode as cumsum } from '../../../popups/create/CreateCumsum';
import { buildCode as datetime } from '../../../popups/create/CreateDatetime';
import { buildCode as encoder } from '../../../popups/create/CreateEncoder';
import { buildCode as expanding } from '../../../popups/create/CreateExpanding';
import { buildCode as replace } from '../../../popups/create/CreateReplace';
import { buildCode as shift } from '../../../popups/create/CreateShift';
import { buildCode as standardize } from '../../../popups/create/CreateStandardized';
import { buildCode as string } from '../../../popups/create/CreateString';
import { buildCode as split } from '../../../popups/create/CreateStringSplitting';
import { buildCode as zscore_normalize } from '../../../popups/create/CreateZScoreNormalize';
import { buildCode as type_conversion } from '../../../popups/create/typeConversionCodeUtils';
import { ValueConfigType } from '../../../popups/replacement/CreateReplacementState';
import { buildCode as spaces } from '../../../popups/replacement/Spaces';
import { buildCode as strings } from '../../../popups/replacement/Strings';
import { buildCode as value } from '../../../popups/replacement/Value';

/**
 * Each of these snippets has been run in Python against the column D-Tale builds for the same settings. They cover text
 * with quotes & backslashes and the options which used to produce code that failed or built something else.
 */
describe('popup code previews', () => {
  it('builds the bins previews', () => {
    expect((bins as any)({ col: { value: 'g' }, operation: 'cut', bins: '3', labels: '' })).toStrictEqual([
      "bins = pd.cut(df['g'], bins=3)",
      'pd.Series(bins.cat.codes.map({i: str(c) for i, c in enumerate(bins.cat.categories)}), index=df.index)',
    ]);
    expect((bins as any)({ col: { value: 'g' }, operation: 'qcut', bins: '2', labels: "lo,it's" })).toStrictEqual([
      "bins = pd.qcut(df['g'], q=2)",
      "pd.Series(bins.cat.codes.map({0: 'lo', 1: 'it\\'s'}), index=df.index)",
    ]);
  });

  it('builds the concatenate previews', () => {
    expect((concatenate as any)({ type: 'col', col: { value: 's' } }, { type: 'val', val: "it's" })).toStrictEqual(
      "df['s'].astype('str') + 'it\\'s'",
    );
    expect((concatenate as any)({ type: 'val', val: '\\x' }, { type: 'col', col: { value: 's' } })).toStrictEqual(
      "'\\\\x' + df['s'].astype('str')",
    );
    expect(
      (concatenate as any)({ type: 'col', col: { value: 'i' } }, { type: 'col', col: { value: 't' } }),
    ).toStrictEqual("df['i'].astype('str') + df['t'].astype('str')");
  });

  it('builds the cumsum previews', () => {
    expect((cumsum as any)({ cols: ['i', 'g'], group: ['t'] })).toStrictEqual("df.groupby(['t'])[['i', 'g']].cumsum()");
    expect((cumsum as any)({ cols: ['i', 'g', 'i2', 'i3', 'i4'], group: ['t'] })).toStrictEqual([
      "df.groupby(['t'])[[",
      "\t'i', 'g', 'i2', 'i3',",
      "\t'i4',",
      ']].cumsum()',
    ]);
  });

  it('builds the datetime previews', () => {
    expect((datetime as any)({ col: 'd', operation: 'conversion', conversion: 'quarter_end' })).toStrictEqual(
      "df['d'].dt.to_period('Q').dt.to_timestamp(how='end').dt.normalize()",
    );
  });

  it('builds the encoder previews', () => {
    expect((encoder as any)({ col: 't', algo: 'feature_hasher', n: '2' })).toStrictEqual([
      'from sklearn.feature_extraction import FeatureHasher',
      "hasher = FeatureHasher(n_features=2, input_type='string')",
      "features = hasher.transform(df[['t']].fillna('nan').astype('str').values)",
      'pd.DataFrame(features.toarray(), index=df.index)',
    ]);
  });

  it('builds the random previews', () => {
    expect((random as any)({ type: 'string' })).toStrictEqual([
      'import random',
      'import string\n',
      'def id_generator(size=10, chars=string.ascii_uppercase + string.digits):',
      "\treturn ''.join(random.choice(chars) for _ in range(size))\n",
      'pd.Series([id_generator() for _ in range(len(df))], index=df.index)',
    ]);
    expect((random as any)({ type: 'string', length: 5, chars: "'" })).toStrictEqual([
      'import random',
      'import string\n',
      'def id_generator(size=10, chars=string.ascii_uppercase + string.digits):',
      "\treturn ''.join(random.choice(chars) for _ in range(size))\n",
      "pd.Series([id_generator(size=5, chars='\\'') for _ in range(len(df))], index=df.index)",
    ]);
    expect((random as any)({ type: 'int', low: '1', high: '2' })).toStrictEqual(
      'pd.Series(np.random.randint(1, high=2, size=len(df)), index=df.index)',
    );
    expect((random as any)({ type: 'float' })).toStrictEqual(
      'pd.Series(np.random.uniform(0, high=1, size=len(df)), index=df.index)',
    );
    expect((random as any)({ type: 'float', low: '2', high: '3' })).toStrictEqual(
      'pd.Series(np.random.uniform(2, high=3, size=len(df)), index=df.index)',
    );
    expect((random as any)({ type: 'bool' })).toStrictEqual(
      'pd.Series(np.random.choice([True, False], len(df)), index=df.index)',
    );
    expect((random as any)({ type: 'choice', choices: "it's" })).toStrictEqual(
      "pd.Series(np.random.choice(['it\\'s'], len(df)), index=df.index)",
    );
    expect((random as any)({ type: 'choice' })).toStrictEqual(
      "pd.Series(np.random.choice(['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z'], len(df)), index=df.index)",
    );
    expect(
      (random as any)({ type: 'date', start: '20260101', end: '20260201', timestamps: false, businessDay: false }),
    ).toStrictEqual([
      "dates = pd.date_range('20260101', '20260201').to_list()",
      'pd.Series(',
      '\t[dates[i] for i in np.random.randint(0, len(dates) - 1, size=len(df))],',
      '\tindex=df.index',
      ')',
    ]);
    expect(
      (random as any)({ type: 'date', start: '20260101', end: '20260201', timestamps: false, businessDay: true }),
    ).toStrictEqual([
      "dates = pd.date_range('20260101', '20260201', freq='B').to_list()",
      'pd.Series(',
      '\t[dates[i] for i in np.random.randint(0, len(dates) - 1, size=len(df))],',
      '\tindex=df.index',
      ')',
    ]);
    expect(
      (random as any)({ type: 'date', start: '20260101', end: '20260201', timestamps: true, businessDay: false }),
    ).toStrictEqual([
      'def pp(start, end, n):',
      '\tstart_u = start.value // 10 ** 9',
      '\tend_u = end.value // 10 ** 9',
      '\treturn pd.DatetimeIndex(',
      "\t\t(10 ** 9 * np.random.randint(start_u, end_u, n, dtype=np.int64)).view('M8[ns]')",
      '\t)',
      '',
      "pp(pd.Timestamp('20260101'), pd.Timestamp('20260201'), len(df))",
    ]);
    expect((random as any)({ type: 'date', timestamps: false, businessDay: false })).toStrictEqual([
      "dates = pd.date_range('19000101', '21991231').to_list()",
      'pd.Series(',
      '\t[dates[i] for i in np.random.randint(0, len(dates) - 1, size=len(df))],',
      '\tindex=df.index',
      ')',
    ]);
  });

  it('builds the replace previews', () => {
    expect(
      (replace as any)({ col: 't', search: 'A', replacement: "it's", caseSensitive: false, regex: false }),
    ).toStrictEqual("df['t'].str.replace('A', 'it\\'s', case=False, regex=False)");
    expect(
      (replace as any)({ col: 's', search: '\\d+', replacement: "it's", caseSensitive: true, regex: true }),
    ).toStrictEqual("df['s'].str.replace('\\\\d+', 'it\\'s', case=True, regex=True)");
    expect(
      (replace as any)({ col: 's', search: "'", replacement: "it's", caseSensitive: true, regex: false }),
    ).toStrictEqual("df['s'].str.replace('\\'', 'it\\'s', case=True, regex=False)");
    expect(
      (replace as any)({ col: 's', search: '\\', replacement: "it's", caseSensitive: true, regex: false }),
    ).toStrictEqual("df['s'].str.replace('\\\\', 'it\\'s', case=True, regex=False)");
    expect(
      (replace as any)({ col: 't', search: 'a', replacement: "it's", caseSensitive: true, regex: false }),
    ).toStrictEqual("df['t'].str.replace('a', 'it\\'s', case=True, regex=False)");
  });

  it('builds the shift previews', () => {
    expect((shift as any)({ col: 't', periods: 1, fillValue: "it's", dtype: 'string' })).toStrictEqual(
      "df['t'].shift(1, fill_value='it\\'s')",
    );
    expect((shift as any)({ col: 'i', periods: 1, fillValue: '0', dtype: 'int64' })).toStrictEqual(
      "df['i'].shift(1, fill_value=0)",
    );
    expect((shift as any)({ col: 'i', periods: 1, fillValue: '0.5', dtype: 'int64' })).toStrictEqual(
      "df['i'].shift(1, fill_value=0.5)",
    );
    expect((shift as any)({ col: 'f', periods: 1, fillValue: '1.5', dtype: 'float64' })).toStrictEqual(
      "df['f'].shift(1, fill_value=1.5)",
    );
    expect((shift as any)({ col: 'f', periods: 1, fillValue: '', dtype: 'float64' })).toStrictEqual("df['f'].shift(1)");
    expect((shift as any)({ col: 'b', periods: 1, fillValue: 'false', dtype: 'bool' })).toStrictEqual(
      "df['b'].shift(1, fill_value=False)",
    );
    expect((shift as any)({ col: 'd', periods: 1, fillValue: '20260101', dtype: 'datetime64[ns]' })).toStrictEqual(
      "df['d'].shift(1, fill_value=pd.Timestamp('20260101'))",
    );
  });

  it('builds the spaces previews', () => {
    expect((spaces as any)('s', { replace: "it's" })).toStrictEqual(
      "df.loc[:, 's'] = df['s'].replace(r'^\\s+$', 'it\\'s', regex=True)",
    );
  });

  it('builds the split previews', () => {
    expect((split as any)({ col: 's', delimiter: "'" })).toStrictEqual("df['s'].str.split('\\'', expand=True)");
    expect((split as any)({ col: 's', delimiter: '\\' })).toStrictEqual("df['s'].str.split('\\\\', expand=True)");
  });

  it('builds the standardize previews', () => {
    expect((standardize as any)({ col: 'g', algo: 'robust' })).toStrictEqual([
      'from sklearn.preprocessing import RobustScaler',
      'transformer = RobustScaler()',
      "transformer.fit_transform(df[['g']]).reshape(-1)",
    ]);
    expect((standardize as any)({ col: 'g', algo: 'quantile' })).toStrictEqual([
      'from sklearn.preprocessing import QuantileTransformer',
      'transformer = QuantileTransformer()',
      "transformer.fit_transform(df[['g']]).reshape(-1)",
    ]);
    expect((standardize as any)({ col: 'g', algo: 'power' })).toStrictEqual([
      'from sklearn.preprocessing import PowerTransformer',
      "transformer = PowerTransformer(method='yeo-johnson', standardize=True)",
      "transformer.fit_transform(df[['g']]).reshape(-1)",
    ]);
  });

  it('builds the string previews', () => {
    expect((string as any)({ cols: ['s', 'i'], joinChar: "'" })).toStrictEqual(
      "df[['s', 'i']].astype('str').fillna('nan').agg('\\''.join, axis=1)",
    );
    expect((string as any)({ cols: ['t', 's'], joinChar: '_' })).toStrictEqual(
      "df[['t', 's']].astype('str').fillna('nan').agg('_'.join, axis=1)",
    );
  });

  it('builds the strings previews', () => {
    expect(
      (strings as any)('s', 'string', { value: "it's", isChar: false, ignoreCase: false, replace: 'z' }),
    ).toStrictEqual([
      'import re',
      '',
      "regex_pat = re.compile(r'^.*' + re.escape('it\\'s') + '.*$', flags=re.UNICODE)",
      "df.loc[:, 's'] = df['s'].replace(regex_pat, 'z', regex=True)",
    ]);
    expect(
      (strings as any)('s', 'string', { value: 'a', isChar: true, ignoreCase: true, replace: "it's" }),
    ).toStrictEqual([
      'import re',
      '',
      "regex_pat = re.compile(r'^.*[' + re.escape('a') + ']+.*$', flags=re.UNICODE | re.IGNORECASE)",
      "df.loc[:, 's'] = df['s'].replace(regex_pat, 'it\\'s', regex=True)",
    ]);
    expect(
      (strings as any)('s', 'string', { value: '\\', isChar: false, ignoreCase: false, replace: 'nan' }),
    ).toStrictEqual([
      'import re',
      '',
      "regex_pat = re.compile(r'^.*' + re.escape('\\\\') + '.*$', flags=re.UNICODE)",
      "df.loc[:, 's'] = df['s'].replace(regex_pat, np.nan, regex=True)",
    ]);
  });

  it('builds the type conversion previews', () => {
    expect((type_conversion as any)({ col: 'dates', to: 'date', applyAllType: false, from: 'string' })).toStrictEqual(
      "pd.to_datetime(df['dates'])",
    );
    expect(
      (type_conversion as any)({ col: 'dates', to: 'date', applyAllType: false, from: 'string', fmt: '%Y%m%d' }),
    ).toStrictEqual("pd.to_datetime(df['dates'], format='%Y%m%d')");
    expect((type_conversion as any)({ col: 'flags', to: 'bool', applyAllType: false, from: 'string' })).toStrictEqual(
      "df['flags'].astype('bool')",
    );
    const integerCode = type_conversion({ col: 'ids', to: 'int', applyAllType: false, from: 'string' });
    expect(integerCode).toEqual(
      expect.arrayContaining([
        'from decimal import Decimal',
        '\tnumber = Decimal(str(value))',
        "\tstr_data = s.map(_decimal_text_to_int64).astype('int64')",
      ]),
    );
    expect(
      (type_conversion as any)({
        col: 'i',
        to: 'bool',
        applyAllType: false,
        from: 'int64',
        cfg: { equals: { active: true, value: '1,3' }, greaterThan: { active: false }, lessThan: { active: false } },
      }),
    ).toStrictEqual(["cond1 = df['i'].isin([1,3])", 'cond1']);
    expect(
      (type_conversion as any)({
        col: 'i',
        to: 'bool',
        applyAllType: false,
        from: 'int64',
        cfg: {
          equals: { active: false },
          greaterThan: { active: true, value: '4' },
          lessThan: { active: true, value: '2' },
        },
      }),
    ).toStrictEqual(["cond1 = (df['i'] > 4)", "cond2 = (df['i'] < 2)", 'cond1 | cond2']);
    expect(
      (type_conversion as any)({
        col: 'i',
        to: 'bool',
        applyAllType: false,
        from: 'int64',
        cfg: { equals: { active: false }, greaterThan: { active: false }, lessThan: { active: false } },
      }),
    ).toStrictEqual('pd.Series(False, index=df.index)');
    expect(
      (type_conversion as any)({ col: 'd', to: 'int', applyAllType: false, from: 'datetime64[ns]', unit: 'YYYYMMDD' }),
    ).toStrictEqual("df['d'].dt.strftime('%Y%m%d').astype(int)");
    expect(
      (type_conversion as any)({ col: 'd', to: 'int', applyAllType: false, from: 'datetime64[ns]', unit: 'ms' }),
    ).toStrictEqual([
      "s = df['d']",
      "epoch = pd.Timestamp(0, tz='UTC').tz_convert(s.dt.tz)",
      '(s - epoch) // pd.Timedelta(milliseconds=1)',
    ]);
    // the popup requires a unit, without one the back end still returns seconds
    expect(
      (type_conversion as any)({ col: 'd', to: 'int', applyAllType: false, from: 'datetime64[ns]' }),
    ).toStrictEqual(['import time', "df['d'].apply(lambda x: time.mktime(x.timetuple())).astype(int)"]);
    expect(
      (type_conversion as any)({ col: 'd', to: 'str', applyAllType: false, from: 'datetime64[ns]', fmt: '%d/%m/%Y' }),
    ).toStrictEqual("df['d'].dt.strftime('%d/%m/%Y')");
    expect(
      (type_conversion as any)({ col: 'd', to: 'str', applyAllType: false, from: 'datetime64[ns]' }),
    ).toStrictEqual("df['d'].dt.strftime('%Y%m%d')");
    expect((type_conversion as any)({ col: 'mixed', to: 'bool', applyAllType: false, from: 'mixed' })).toStrictEqual([
      'import numpy as np',
      'bool_map = dict(true=True, false=False)',
      "df['mixed'].apply(lambda b: bool_map.get(str(b).lower(), np.nan))",
    ]);
    expect((type_conversion as any)({ col: 'mixed', to: 'float', applyAllType: false, from: 'mixed' })).toStrictEqual(
      'pd.to_numeric(df[\'mixed\'], errors="coerce")',
    );
    expect((type_conversion as any)({ col: 'mixed', to: 'str', applyAllType: false, from: 'mixed' })).toStrictEqual(
      "df['mixed'].astype('str')",
    );
  });

  it('builds the value previews', () => {
    expect((value as any)('t', 'string', [{ type: 'raw', value: 'ab', replace: "it's" }])).toStrictEqual([
      "s = df['t']",
      's = s.replace({',
      "\t'ab': 'it\\'s',",
      '})',
    ]);
    expect((value as any)('t', 'string', [{ type: 'raw', value: "it's", replace: 'x' }])).toStrictEqual([
      "s = df['t']",
      's = s.replace({',
      "\t'it\\'s': 'x',",
      '})',
    ]);
  });

  it('builds the zscore normalize previews', () => {
    expect((zscore_normalize as any)({ col: 'g' })).toStrictEqual("(df['g'] - df['g'].mean()) / df['g'].std(ddof=0)");
  });
});

describe('popup code preview edge cases', () => {
  it('wraps long lists of cumulative sum columns', () => {
    const cols = ['a', 'b', 'c', 'd', 'e'];
    expect(cumsum({ cols })).toStrictEqual(['df[[', "\t'a', 'b', 'c', 'd',", "\t'e',", ']].cumsum()']);
  });

  it('leaves a boolean fill value out until it is a boolean', () => {
    expect(shift({ col: 'b', periods: 1, fillValue: 'mayb', dtype: 'bool' })).toBe("df['b'].shift(1)");
    expect(shift({ col: 'c', periods: 1, fillValue: 'a', dtype: 'category' })).toBe("df['c'].shift(1, fill_value='a')");
  });

  it('keeps only letters', () => {
    const code = cleaning({ col: 'foo', cleaners: [CleanerType.KEEP_ALPHA] });
    expect(code).toContain("s = s.map(lambda x: ''.join(c for c in x if c.isalpha()), na_action='ignore')");
  });

  it('replaces a missing value', () => {
    const cfgs = [{ type: ValueConfigType.RAW, value: 'nan', replace: 'x' }];
    expect(value('foo', 'string', cfgs)).toContain("\tnp.nan: 'x',");
  });
});

describe('expanding preview', () => {
  it.each([
    ['mad', "df['a'].expanding(2).apply(lambda s: (s - s.mean()).abs().mean(), raw=False)"],
    ['prod', "df['a'].expanding(2).apply(lambda s: s.prod(), raw=False)"],
    ['sum', "df['a'].expanding(2).sum()"],
  ])('builds code for %s', (agg, expected) => {
    expect(expanding({ col: 'a', periods: 2, agg })).toBe(expected);
  });
});
