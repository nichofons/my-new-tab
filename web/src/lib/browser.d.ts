// The small part of Firefox's WebExtension API this page uses. Absent when running under Vite's dev server.
declare const browser:
  | {
      storage: {
        local: {
          get(key: string): Promise<Record<string, unknown>>;
          set(items: Record<string, unknown>): Promise<void>;
        };
      };
      runtime?: {
        sendNativeMessage?(application: string, message: unknown): Promise<unknown>;
      };
    }
  | undefined;
