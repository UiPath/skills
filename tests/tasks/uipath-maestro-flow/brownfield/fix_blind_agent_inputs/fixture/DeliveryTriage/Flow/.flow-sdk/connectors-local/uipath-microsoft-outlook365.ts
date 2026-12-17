import { descriptor, type ConnectorValue } from "@uipath/maestro-builder-sdk";

export interface MessageInput {
  /** The importance of the email */
  importance?: ConnectorValue<string>;
  /** The secondary recipients of the email, separated by comma (,) */
  ccRecipients?: ConnectorValue<string>;
  body?: ConnectorValue<BodyInput>;
  /** The hidden recipients of the email, separated by comma (,) */
  bccRecipients?: ConnectorValue<string>;
  /** The main recipients of the email, separated by comma(,) */
  toRecipients: ConnectorValue<string>;
  /** The subject of the email */
  subject?: ConnectorValue<string>;
  /** The email addresses to use when replying, separated by comma (,) */
  replyTo?: ConnectorValue<string>;
}

export interface BodyInput {
  /** Specifies the format of the email body, such as plain text or HTML. */
  contentType?: ConnectorValue<string>;
  /** The body of the email */
  content?: ConnectorValue<string>;
}

export interface SendEmailInputs {
  message: ConnectorValue<MessageInput>;
  /** Indicates if the email should be saved in the sent items folder. */
  saveToSentItems?: ConnectorValue<boolean>;
  /** Send an email message. By default, the email will be saved as draft. */
  saveAsDraft?: ConnectorValue<boolean>;
  /** Returns the sent message's identifiers (message ID, conversation ID, internet message ID, status) when set to true. If set to false, response only contains status. */
  includeMessageDetails?: ConnectorValue<boolean>;
  /** The file to attach to the email */
  file?: ConnectorValue<string>;
}

export interface SendEmailOutputs {
  status?: string;
  /** A unique identifier for the sent email or saved draft. */
  id?: string;
  /** Unique identifier for the email conversation thread. Use this with the List Emails / Get Newest Email Conversation ID filter to track incoming replies. */
  conversationId?: string;
  /** A unique identifier for the email message on the internet. */
  internetMessageId?: string;
}

/** Send Email — uipath.connector.uipath-microsoft-outlook365.send-email */
export const SendEmail = descriptor<SendEmailInputs, SendEmailOutputs>()({
  nodeType: "uipath.connector.uipath-microsoft-outlook365.send-email",
  version: "1.0.0",
  requiresConnection: true,
  requiresFolderKey: true,
} as const);
