package com.boardgame.hub;

import android.os.Bundle;

import com.codetrixstudio.capacitor.GoogleAuth.GoogleAuth;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // Explicit registration for @codetrix-studio/capacitor-google-auth.
        // Auto-registration (via plugin manifest) is flaky with Capacitor 8
        // for this specific plugin: without this call, signIn() never
        // resolves because the native bridge can't dispatch to the plugin.
        registerPlugin(GoogleAuth.class);
        super.onCreate(savedInstanceState);
    }
}
