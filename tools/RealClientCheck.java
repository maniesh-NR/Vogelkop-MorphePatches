package app.template.extension.downloads;

import android.app.Activity;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.util.Log;

/** Disposable offline Android device only. The unmodified extension owns all manager UI. */
public final class RealClientCheck extends Activity {
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        int index = getIntent().getIntExtra("probe", 1);
        if (index != 1 && index != 2) throw new IllegalArgumentException();
        String file = "probe" + index + ".zip";
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(0, 200, 0, 0);
        Object profile = new Object();
        Object sheet = new Object();
        ExternalDownload.profile(profile, false);
        ExternalDownload.bind(sheet, panel, profile, "http://files.example.org/" + file);
        if (panel.getChildCount() != 1) throw new AssertionError("Missing manager selector");
        Button confirm = new Button(this);
        confirm.setText("Download " + file);
        confirm.setOnClickListener(view -> {
            boolean handedOff = ExternalDownload.handoff(sheet, file);
            Log.i("RealClientCheck", file + " handoff=" + handedOff);
            if (handedOff) confirm.setEnabled(false);
        });
        panel.addView(confirm);
        setContentView(panel);
    }
}
