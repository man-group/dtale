import { buildCleaningCode } from '../../../popups/create/codeSnippets';
import { CleanerType, CreateColumnType } from '../../../popups/create/CreateColumnState';

describe('buildCleaningCode', () => {
  const buildCode = (cleaner: CleanerType): unknown =>
    buildCleaningCode({ type: CreateColumnType.CLEANING, col: 'foo', cleaners: [cleaner] } as any);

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
