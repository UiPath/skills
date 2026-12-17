const appVars: Record<string, unknown> = { Orders: [], Quantity: 0, UnitPrice: 0, OrderTotal: 0, Status: '' };

/** An app variable's current value. */
export function getAppVar<T = unknown>(name: string): T {
  return appVars[name] as T;
}

/** Sets an app variable. */
export function setAppVar(name: string, value: unknown): void {
  appVars[name] = value;
}

/** Stands in for a value the converter could not convert. */
export function notConvertedValue(vb: string): string {
  return `[not converted: ${vb}]`;
}
