package com.lanarena.app;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * 局域网擂台 安卓外壳：一个全屏 WebView + 一个输入地址的界面。
 * 游戏逻辑全在电脑端的服务里，这个 APK 只负责打开它。
 */
public class MainActivity extends Activity {

    private static final String PREF = "lan_arena";
    private static final String KEY_URL = "last_url";
    private static final String DEFAULT_URL = "http://192.168.1.23:8770/";

    private WebView web;
    private LinearLayout setup;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        final LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.parseColor("#0B0F16"));
        root.setGravity(Gravity.CENTER);

        float d = getResources().getDisplayMetrics().density;
        int pad = (int) (22 * d);

        // ---------- 地址输入页 ----------
        setup = new LinearLayout(this);
        setup.setOrientation(LinearLayout.VERTICAL);
        setup.setGravity(Gravity.CENTER);
        setup.setPadding(pad * 2, pad, pad * 2, pad);

        TextView title = new TextView(this);
        title.setText("局域网擂台");
        title.setTextColor(Color.parseColor("#4FD1E0"));
        title.setTextSize(28);
        title.setGravity(Gravity.CENTER);
        setup.addView(title);

        TextView tip = new TextView(this);
        tip.setText("输入电脑上控制台打印的「学生入口」地址\n例如 http://192.168.1.23:8770/");
        tip.setTextColor(Color.parseColor("#7D8B9E"));
        tip.setTextSize(13);
        tip.setGravity(Gravity.CENTER);
        tip.setPadding(0, pad / 2, 0, pad);
        setup.addView(tip);

        final EditText input = new EditText(this);
        input.setHint(DEFAULT_URL);
        input.setText(getSharedPreferences(PREF, MODE_PRIVATE).getString(KEY_URL, ""));
        input.setSingleLine(true);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setTextColor(Color.parseColor("#DBE4EF"));
        input.setHintTextColor(Color.parseColor("#4A5A6B"));
        LinearLayout.LayoutParams inp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        inp.bottomMargin = pad / 2;
        setup.addView(input, inp);

        Button go = new Button(this);
        go.setText("进入擂台");
        go.setTextSize(17);
        go.setAllCaps(false);
        go.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                String u = input.getText().toString().trim();
                if (u.length() == 0) u = DEFAULT_URL;
                if (!u.startsWith("http")) u = "http://" + u;
                if (!u.endsWith("/")) u = u + "/";
                getSharedPreferences(PREF, MODE_PRIVATE).edit().putString(KEY_URL, u).apply();
                enter(u);
            }
        });
        setup.addView(go, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // ---------- 游戏页 ----------
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0B0F16"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setUseWideViewPort(false);
        s.setLoadWithOverviewMode(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        web.setWebViewClient(new WebViewClient());
        web.setWebChromeClient(new WebChromeClient());
        web.setVisibility(View.GONE);

        root.addView(setup, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        root.addView(web, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        setContentView(root);
    }

    private void enter(String url) {
        setup.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        web.loadUrl(url);
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.getVisibility() == View.VISIBLE) {
            web.loadUrl("about:blank");
            web.setVisibility(View.GONE);
            setup.setVisibility(View.VISIBLE);
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}