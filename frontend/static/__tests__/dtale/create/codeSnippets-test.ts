import { buildCleaningCode } from '../../../popups/create/codeSnippets';
import { CleanerType, CreateColumnType } from '../../../popups/create/CreateColumnState';

describe('buildCleaningCode', () => {
  const buildCode = (cleaner: CleanerType): unknown =>
    buildCleaningCode({ type: CreateColumnType.CLEANING, col: 'foo', cleaners: [cleaner] } as any);

  it.each([
    [CleanerType.DROP_MULTISPACE, "s = s.str.replace(r'[ ]+', ' ', regex=True)"],
    [CleanerType.DROP_ALL_SPACE, "s = s.str.replace(r'[ ]+', '', regex=True)"],
    [CleanerType.DROP_NUMBERS, "s = s.str.replace(r'[\\d]+', '', regex=True)"],
    [CleanerType.ADD_WORD_NUMBER_SPACE, "s = s.str.replace(r'(\\d+(\\.\\d+)?)', r' \\1 ', regex=True)"],
  ])('builds the code for %s', (cleaner, line) => {
    expect(buildCode(cleaner)).toEqual(["s = df['foo']", line]);
  });

  it('imports string to drop punctuation', () => {
    expect(buildCode(CleanerType.DROP_PUNCTUATION)).toEqual([
      "s = df['foo']",
      'import string\n',
      "s = s.map(lambda x: x.translate(str.maketrans('', '', string.punctuation)), na_action='ignore')",
    ]);
  });

  it('quotes stop words', () => {
    const code = buildCleaningCode({ col: 'foo', cleaners: [CleanerType.STOPWORDS], stopwords: ["it's", 'do'] });
    expect(code).toContain(`\treturn ' '.join([w for w in x.split(' ') if w not in ["it's","do"]])`);
  });

  it('builds the code for stop words without a list', () => {
    expect(buildCode(CleanerType.STOPWORDS)).toContain(`\treturn ' '.join([w for w in x.split(' ') if w not in []])`);
  });

  it.each([
    [undefined, 'english'],
    ['french', 'french'],
  ])('builds the code for nltk stop words with language %s', (language, expected) => {
    const code = buildCleaningCode({ col: 'foo', cleaners: [CleanerType.NLTK_STOPWORDS], language });
    expect(code).toContain(`nltk_stopwords_set = set(nltk.corpus.stopwords.words('${expected}'))\n`);
    expect(code).toContain("s = s.map(clean_nltk_stopwords, na_action='ignore')");
  });

  it('only updates values which consist of spaces', () => {
    expect(buildCode(CleanerType.SPACE_VALS_TO_EMPTY)).toEqual([
      "s = df['foo']",
      "s = s.str.replace(r'^[ ]+$', '', regex=True)",
    ]);
  });

  it('replaces hyphens with spaces', () => {
    expect(buildCode(CleanerType.REPLACE_HYPHEN_W_SPACE)).toEqual([
      "s = df['foo']",
      "s = s.str.replace(r'[‐᠆﹣－⁃−\\-]+', ' ', regex=True)",
    ]);
  });

  it('removes control and format characters', () => {
    expect(buildCode(CleanerType.HIDDEN_CHARS)).toEqual([
      "s = df['foo']",
      'hidden_chars = (',
      "\t'\\x00-\\x08\\x0e-\\x1f\\x7f-\\x84\\x86-\\x9f\\xad\\u061c\\u180e\\u200b\\u200e\\u200f'",
      "\t'\\u202a-\\u202e\\u2060-\\u2064\\u2066-\\u206f\\ufeff\\ufff9-\\ufffb'",
      ')',
      "s = s.str.replace('[' + hidden_chars + ']+', '', regex=True)",
    ]);
  });
});
