// Payroll.solution.ts: written by solution-sdk decompile from Payroll.uipx and resources/solution_folder/.
// Left out, because a member makes them and refresh keeps them:
//   Package/Helper
//   Process/Helper
// The bindings of Helper could not be read, so every resource no member's package or process names is stated below.
import { project, solution } from '@uipath/maestro-solution-sdk';

export default solution('Payroll', { id: '07920a86-0280-4320-9af0-70f18b186140' })
  .projects(
    project('./Helper', { id: 'e684c03c-115c-466e-9f95-183b24bbafe5' }),
  )
  .build();
