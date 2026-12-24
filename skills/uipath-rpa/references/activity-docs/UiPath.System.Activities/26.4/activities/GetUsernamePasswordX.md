# Get Username/Password

`UiPath.Activities.System.GetUsernamePasswordX`

Securely store and load usernames and passwords.

**Package:** `UiPath.System.Activities`
**Category:** System.Dialog
**Platform:** Windows only

## Properties

### Input

| Name | Display Name | Kind | Type | Required | Default | Description |
|------|-------------|------|------|----------|---------|-------------|
| CredentialName | Credential Name | InArgument | `string` | Yes* | — | The name used to look up the credential. *Required when `CredentialsSource` is `CredentialsManager`. |
| OrchestratorCredentialName | Orchestrator credential name | InArgument | `string` | No | — | The name of the credential asset stored in Orchestrator. |
| TimeoutInSeconds | Timeout (in seconds) | InArgument | `int` | No | — | How long to wait for user input before timing out. |

### Configuration

| Name | Display Name | Type | Default | Description |
|------|-------------|------|---------|-------------|
| AutosubmitTimeoutSeconds | Autosubmit timeout seconds | `int` | `AutosubmitTimeout` | Number of seconds before the dialog auto-submits when credentials are pre-filled. |
| CredentialsSource | Credentials source | `CredentialSource` | `CredentialSource.CredentialsManager` | Where to load the credentials from (Windows Credential Manager or Orchestrator asset). |

### Output

| Name | Display Name | Kind | Type | Description |
|------|-------------|------|------|-------------|
| Credential | Credential | OutArgument | `PasswordCredentials` | The retrieved or entered credentials, containing both username and secure password. |

## Enum Reference

### CredentialSource

| Value | Description |
|-------|-------------|
| `CredentialsManager` | Load from the Windows Credential Manager |
| `Orchestrator` | Load from an Orchestrator credential asset |

## XAML Example

```xml
<uas:GetUsernamePasswordX
  xmlns:uas="clr-namespace:UiPath.Activities.System;assembly=UiPath.System.Activities"
  CredentialName="MyApp"
  CredentialsSource="CredentialsManager">
  <uas:GetUsernamePasswordX.Credential>
    <OutArgument x:TypeArguments="ui:PasswordCredentials">[myCredential]</OutArgument>
  </uas:GetUsernamePasswordX.Credential>
</uas:GetUsernamePasswordX>
```

## Notes

- `AppOrSite`, `UserName`, `Password`, `CredentialNameProperty` and the warning texts exist only in the designer. Do not write them in XAML.
- This activity is only supported on Windows.
- The `Credential` output is a `PasswordCredentials` object with `Username`, `SecurePassword` and `Password`. `Password` is plain text, so prefer `SecurePassword`.
- When `CredentialsSource` is `Orchestrator`, provide `OrchestratorCredentialName` to identify the asset.
- Hidden properties (`CredentialName`, `OrchestratorCredentialName`, `OrchestratorFolderPath`) are not visible in the Designer panel by default.
