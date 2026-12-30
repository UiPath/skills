import { concat } from '../lib/compat';
import { getAppVar, notConvertedInput, setAppVar } from '../lib/runtime';

/** Greeting.text */
export function greetingText(): string {
  return concat('Hello, ', getAppVar<string>('CustomerName'), '!');
}

/** Recalculate.click: Set Value (Total). */
export function Recalculate_click(): void {
  // TODO(conversion): the value of this Set Value rule did not convert.
  setAppVar('Total', notConvertedInput('Quantity * UnitPrice'));
}
