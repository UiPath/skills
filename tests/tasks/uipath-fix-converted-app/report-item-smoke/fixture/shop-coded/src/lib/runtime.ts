const appVars: Record<string, unknown> = { CustomerName: '', Quantity: 0, UnitPrice: 0, Total: 0 };

/** An app variable's current value. */
export function getAppVar<T = unknown>(name: string): T {
  return appVars[name] as T;
}

/** Sets an app variable. */
export function setAppVar(name: string, value: unknown): void {
  appVars[name] = value;
}

/** Stands in for a rule input the converter could not convert. It throws: the rule never ran. */
export function notConvertedInput(vb: string): never {
  throw new Error(`not converted: ${vb}`);
}
