import { logMessage, showMessage } from './lib/rules';
import { getAppVar, notConvertedValue, setAppVar } from './lib/runtime';

/** MainPage_MainPage_load.xaml */
export async function MainPage_MainPage_load(): Promise<void> {
  setAppVar('Status', 'Loading');
  logMessage(notConvertedValue('"Loaded " & AppVariable.Orders.Count & " orders"'));
  setAppVar('Status', getAppVar<unknown[]>('Orders').length === 0 ? 'Empty' : 'Loaded');
}

/** MainPage_Save_click.xaml */
export async function MainPage_Save_click(): Promise<void> {
  throw new Error('MultipleAssign was not converted (activity Save.MultipleAssign_1)');
  showMessage('Order saved');
  throw new Error('SendInterimResult was not converted (activity Save.SendInterimResult_1)');
}
