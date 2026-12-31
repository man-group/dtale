/** A Python string literal for any text, so quotes & backslashes can't break the code shown in popups */
export const pyStr = (value: unknown): string =>
  `'${`${value}`.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/\n/g, '\\n').replace(/\r/g, '\\r')}'`;

/** A comma separated list of Python string literals */
export const pyStrs = (values: unknown[]): string => values.map(pyStr).join(', ');
