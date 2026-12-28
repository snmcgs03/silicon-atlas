// SPDX-License-Identifier: GPL-2.0
/*
 * Two-stage watchdog of the Silicon Atlas SoC (rtl/soc/soc_wdt.sv), compatible "atlas,wdt".
 * The counter runs LOAD cycles to a first expiry (interrupt, BITE1) and LOAD more to a second expiry, which
 * resets the SoC when RSTEN is set. The driver sets LOAD to half the timeout, so the reset comes after the
 * full timeout. Registers: 0x00 CTRL (EN, RSTEN, LOCK), 0x04 LOAD, 0x08 COUNT, 0x0C KICK (key 0x5A5A5A5A),
 * 0x10 STATUS (BITE1). Silicon Atlas, Volume 31.
 */
#include <linux/bitops.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/watchdog.h>

#define ATLAS_WDT_CTRL		0x00
#define  ATLAS_WDT_EN		BIT(0)
#define  ATLAS_WDT_RSTEN	BIT(1)
#define  ATLAS_WDT_LOCK		BIT(31)
#define ATLAS_WDT_LOAD		0x04
#define ATLAS_WDT_COUNT		0x08
#define ATLAS_WDT_KICK		0x0c
#define  ATLAS_WDT_KEY		0x5a5a5a5a
#define ATLAS_WDT_STATUS	0x10
#define  ATLAS_WDT_BITE1	BIT(0)

static bool nowayout = WATCHDOG_NOWAYOUT;
module_param(nowayout, bool, 0);
MODULE_PARM_DESC(nowayout, "Watchdog cannot be stopped once started");

struct atlas_wdt {
	struct watchdog_device wdd;
	void __iomem *base;
	u32 rate;			/* counter clock in Hz */
};

static u32 atlas_wdt_load(struct atlas_wdt *w, unsigned int timeout)
{
	u64 half = (u64)timeout * w->rate / 2;		/* two stages make one timeout */

	return half > U32_MAX ? U32_MAX : (u32)half;
}

static int atlas_wdt_ping(struct watchdog_device *wdd)
{
	struct atlas_wdt *w = watchdog_get_drvdata(wdd);

	writel(ATLAS_WDT_KEY, w->base + ATLAS_WDT_KICK);	/* reloads COUNT and clears BITE1 */
	return 0;
}

static int atlas_wdt_start(struct watchdog_device *wdd)
{
	struct atlas_wdt *w = watchdog_get_drvdata(wdd);

	if (readl(w->base + ATLAS_WDT_CTRL) & ATLAS_WDT_LOCK)
		return -EPERM;			/* locked by firmware: settings are read-only until reset */
	writel(atlas_wdt_load(w, wdd->timeout), w->base + ATLAS_WDT_LOAD);
	atlas_wdt_ping(wdd);
	writel(ATLAS_WDT_EN | ATLAS_WDT_RSTEN, w->base + ATLAS_WDT_CTRL);
	return 0;
}

static int atlas_wdt_stop(struct watchdog_device *wdd)
{
	struct atlas_wdt *w = watchdog_get_drvdata(wdd);

	if (readl(w->base + ATLAS_WDT_CTRL) & ATLAS_WDT_LOCK)
		return -EPERM;
	writel(0, w->base + ATLAS_WDT_CTRL);
	return 0;
}

static int atlas_wdt_set_timeout(struct watchdog_device *wdd, unsigned int timeout)
{
	struct atlas_wdt *w = watchdog_get_drvdata(wdd);

	if (readl(w->base + ATLAS_WDT_CTRL) & ATLAS_WDT_LOCK)
		return -EPERM;
	wdd->timeout = timeout;
	writel(atlas_wdt_load(w, timeout), w->base + ATLAS_WDT_LOAD);
	if (watchdog_active(wdd))
		atlas_wdt_ping(wdd);
	return 0;
}

static unsigned int atlas_wdt_get_timeleft(struct watchdog_device *wdd)
{
	struct atlas_wdt *w = watchdog_get_drvdata(wdd);
	u64 left = readl(w->base + ATLAS_WDT_COUNT);

	if (!(readl(w->base + ATLAS_WDT_STATUS) & ATLAS_WDT_BITE1))
		left += readl(w->base + ATLAS_WDT_LOAD);	/* the second stage is still to come */
	return div_u64(left, w->rate);
}

static const struct watchdog_info atlas_wdt_info = {
	.identity = "Silicon Atlas watchdog",
	.options = WDIOF_SETTIMEOUT | WDIOF_KEEPALIVEPING | WDIOF_MAGICCLOSE,
};

static const struct watchdog_ops atlas_wdt_ops = {
	.owner = THIS_MODULE,
	.start = atlas_wdt_start,
	.stop = atlas_wdt_stop,
	.ping = atlas_wdt_ping,
	.set_timeout = atlas_wdt_set_timeout,
	.get_timeleft = atlas_wdt_get_timeleft,
};

static int atlas_wdt_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct atlas_wdt *w;

	w = devm_kzalloc(dev, sizeof(*w), GFP_KERNEL);
	if (!w)
		return -ENOMEM;
	w->base = devm_platform_ioremap_resource(pdev, 0);
	if (IS_ERR(w->base))
		return PTR_ERR(w->base);
	if (of_property_read_u32(dev->of_node, "clock-frequency", &w->rate) || !w->rate)
		return dev_err_probe(dev, -EINVAL, "missing clock-frequency\n");

	w->wdd.info = &atlas_wdt_info;
	w->wdd.ops = &atlas_wdt_ops;
	w->wdd.parent = dev;
	w->wdd.min_timeout = 1;
	w->wdd.max_timeout = div_u64(2ULL * U32_MAX, w->rate);
	w->wdd.timeout = min(30u, w->wdd.max_timeout);
	watchdog_init_timeout(&w->wdd, 0, dev);		/* "timeout-sec" in the device tree, if present */
	watchdog_set_nowayout(&w->wdd, nowayout);
	watchdog_stop_on_reboot(&w->wdd);
	watchdog_set_drvdata(&w->wdd, w);
	if (readl(w->base + ATLAS_WDT_CTRL) & ATLAS_WDT_EN)
		set_bit(WDOG_HW_RUNNING, &w->wdd.status);	/* started by the boot loader: keep it fed */
	return devm_watchdog_register_device(dev, &w->wdd);
}

static const struct of_device_id atlas_wdt_of_match[] = {
	{ .compatible = "atlas,wdt" },
	{ }
};
MODULE_DEVICE_TABLE(of, atlas_wdt_of_match);

static struct platform_driver atlas_wdt_driver = {
	.probe = atlas_wdt_probe,
	.driver = { .name = "atlas-wdt", .of_match_table = atlas_wdt_of_match },
};
module_platform_driver(atlas_wdt_driver);

MODULE_DESCRIPTION("Silicon Atlas SoC two-stage watchdog");
MODULE_AUTHOR("Shashank Nadig M");
MODULE_LICENSE("GPL");
