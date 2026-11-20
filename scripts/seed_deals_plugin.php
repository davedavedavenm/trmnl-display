<?php
require '/var/www/html/vendor/autoload.php';
$app = require '/var/www/html/bootstrap/app.php';

use Illuminate\Contracts\Console\Kernel;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;

$app->make(Kernel::class)->bootstrap();

$name = 'Wishlist Deals';
$pollingUrl = getenv('PRICEBUDDY_DEALS_URL') ?: 'http://192.168.1.113:8099/deals.json';
$existing = DB::table('plugins')->where('name', $name)->first();

$markup = <<<'LIQUID'
<div class="layout layout--col">
  <div class="title_bar">
    <span class="title">WISHLIST DEALS</span>
    <span class="instance">{{ counts.deals_now }} active · {{ counts.all_time_lows }} ATL</span>
  </div>
  <div class="list">
    {% for deal in deals limit:5 %}
    <div class="item">
      <div class="meta"><span class="index">{{ deal.category }}</span></div>
      <div class="content">
        <span class="title title--small">{{ deal.short_title }}</span>
        <span class="description">£{{ deal.current_price }} ({{ deal.pct_vs_median }}% vs 60d med)</span>
      </div>
    </div>
    {% endfor %}
  </div>
</div>
LIQUID;

if ($existing) {
    DB::table('plugins')->where('id', $existing->id)->update([
        'data_strategy' => 'polling',
        'polling_url' => $pollingUrl,
        'polling_verb' => 'get',
        'markup_language' => 'liquid',
        'render_markup' => $markup,
        'updated_at' => now(),
    ]);
    echo "updated Wishlist Deals plugin id={$existing->id}\n";
} else {
    $id = DB::table('plugins')->insertGetId([
        'uuid' => (string) Str::uuid(),
        'user_id' => 1,
        'name' => $name,
        'data_stale_minutes' => 1440,
        'data_strategy' => 'polling',
        'polling_url' => $pollingUrl,
        'polling_verb' => 'get',
        'render_markup' => $markup,
        'author_name' => 'trmnl-display',
        'is_native' => 0,
        'markup_language' => 'liquid',
        'no_bleed' => 0,
        'dark_mode' => 0,
        'plugin_type' => 'recipe',
        'alias' => 0,
        'framework_version' => '2.3.7',
        'created_at' => now(),
        'updated_at' => now(),
    ]);
    echo "inserted Wishlist Deals plugin id={$id}\n";
}
