// extend exists classes
Date.parseW3C = function(str) {
    var a = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2}(?:\.\d*)?)\+/.exec(str);
    if (a) {
        return new Date(Date.UTC(+a[1], +a[2] - 1, +a[3], +a[4], +a[5], +a[6]));
    }
    return null;
};

Date.serverNow = function() {
	var diff = Date.serverDiff ? Date.serverDiff : 0;
	return Date.now() - diff;
}

String.paddy = function(n, p, c) {
    var pad_char = typeof c !== 'undefined' ? c : '0';
    var pad = new Array(1 + p).join(pad_char);
    return (pad + n).slice(-pad.length);
};

if (!Object.keys) {
	Object.keys = function(obj) {
		var a = [];
		for(a[a.length] in obj) {};
		return a ;
	}
}

var MessageCenter = Spine.Controller.create({
	elements: {
		"#box": "box",
		"#enpty": "enpty",
		"#messageGroupTmpl": "groupTmpl",
		"#messageTmpl": "messageTmpl",
		"#messageMoreTmpl": "moreTmpl",
		"#messageBox": "messageBox",
		"#groupBottomTmpl": "groupBottomTmpl",
		"#limitTmpl": "limitTmpl",
		".sendGift": "btnSendGift"
	},

	events: {
		"click .message .accept": "accept",
		"click .message .ignore": "ignore",
		"click .message-more": "showMore",
		"mouseenter .message": "toggleIgnore",
		"mouseleave .message": "toggleIgnore",
		"click .sendGift": "sendGift",
		"hide": "exec"
	},

	init: function () {
		this.pageSize = 5;
		this.box.show();
		this.enpty.hide();
		this.el.on("shown", this.proxy(this.render));
		this.el.on("hidden", this.proxy(function() {
			myApp.messageShown = false;
		}));

		this.messageQueue = {};
		this.execing = false;
		setInterval(this.proxy(this.exec), 5000);
		setInterval(this.proxy(this.updateCount), 60000);
	},

	exec: function() {
		var msgs = [];
		var i = 30;
		var processMsgIds = Object.keys(this.messageQueue);
		while (i > 0 && processMsgIds.length > 0) {
			var msgId = processMsgIds.shift();
			msgs.push({messageId: msgId, method: this.messageQueue[msgId]});
			i --;
		}

		if (msgs.length > 0 && !this.execing) {
			this.execing = true;
			$.ajax({
				type: "POST",
				url: this.socialUri,
				dataType: "json",
				data: {signed_request: this.fbSigned, type: "readMessages", data: msgs, ts: (new Date()).valueOf()}
			}).done(this.proxy(function (data) {
				for (var i=0; i < msgs.length; i++) {
					var msgId = msgs[i]["messageId"];
					delete this.messageQueue[msgId];
				}
				(myApp.getMovie()) && (myApp.getMovie())["pushUpdate"] && (myApp.getMovie())["pushUpdate"]();
				this.execing = false;
			}));
		}
	},

	updateCount: function() {
		if (Object.keys(this.messageQueue).length === 0) {
			$.ajax({
				type: "POST",
				url: this.socialUri,
				dataType: "json",
				data: {signed_request: this.fbSigned, type: "getMessageCount", ts: (new Date()).valueOf()}
			}).done(this.proxy(function (data) {
				myApp.updateMsgCount(data.count);
			}));
		}
	},

	jscroll: function() {
		var bgUrl = "url( "+ myApp.cdnBack + "/image/scroll-bg.png)";
		this.messageBox.jscroll({
			W:"15px",
			BgUrl: bgUrl,
			Bg:"right 0 repeat-y",
			Bar: {
				Pos:"up",
				Bd:{ Out:"#00526c", Hover:"#004A66", Focus:"#00182e" },
				Bg:{ Out:"-48px 0 repeat-y",Hover:"-60px 0 repeat-y",Focus:"-73px 0 repeat-y" }
			},
			Btn:{
				btn:true,
				uBg: {Out:"0 0",Hover:"-16px 0",Focus:"-32px 0" },
				dBg: {Out:"0 -15px",Hover:"-16px -15px",Focus:"-32px -15px"}
			},
			Fn:function(){}
		});
	},

	sendGift: function () {
		this.el.modal("hide");
		window.myApp.showGiftPopup();
	},

	setDatasource: function (datasource, count) {
		count = count - Object.keys(this.messageQueue).length;
		myApp.updateMsgCount(count);
		this.datasource = datasource;
	},

	render: function () {
		for (var i in this.datasource) {
			var group = this.groupTmpl.tmpl(this.datasource[i]);
			var length = 0;
			for (var j in this.datasource[i]["messages"]) {
				var message = this.datasource[i]["messages"][j];
				if (this.messageQueue[message._id]) {
					delete this.datasource[i]["messages"][j];
				}
				else {
					length ++;
				}
			}
			if (length === 0) {
				delete this.datasource[i];
			}
		}

		if (this.datasource !== null && Object.keys(this.datasource).length > 0) {
			this.box.show();
			this.enpty.hide();
			this.messageBox.empty();

			for (var i in this.datasource) {
				var group = this.groupTmpl.tmpl(this.datasource[i]).appendTo(this.messageBox);
				var length = 0;
				for (var j in this.datasource[i]["messages"]) {
					length++;
					var message = this.datasource[i]["messages"][j];
					if (length > this.pageSize) {
						message["hidden"] = true;
					}

					var html = this.messageTmpl.tmpl(message);
					html.appendTo($(".group-box", group));
				}
				$("ul.message:first", group).addClass("first");

				if (length > this.pageSize) {
					var leftCount = length - this.pageSize;
					var moreEl = this.moreTmpl.tmpl();
					moreEl.find(".count").text(leftCount);
					moreEl.insertAfter($(".group-box", group));
				}
				else {
					var bottomEl = this.groupBottomTmpl.tmpl();
					bottomEl.insertAfter($(".group-box", group));
				}
			}
			this.jscroll();
		}
		else {
			this.box.hide();
			this.enpty.show();
		}
	},

	show: function () {
		this.el.modal("show");
	},

	showMore: function (e) {
		$(e.currentTarget).prev().children(".message").show();
		this.groupBottomTmpl.tmpl().insertBefore($(e.currentTarget));
		$(e.currentTarget).remove();
		this.jscroll();
	},

	popMessage: function (messageId) {
		var currentMessage = $("#" + messageId);
		var currentGroup = currentMessage.parents(".group:eq(0)");
		if (currentGroup.find(".message").length === 1) {
			currentGroup.remove();
		}
		else {
			if (currentGroup.find(".message:hidden").length > 0) {
				$(currentGroup.find(".message:hidden").get(0)).show();
				var leftCount = currentGroup.find(".message:hidden").length;
				var messageMore = $(currentGroup.find(".message-more").get(0));
				if (leftCount > 0) {
					var moreEl = this.moreTmpl.tmpl();
					moreEl.find(".count").text(leftCount);
					moreEl.insertAfter(messageMore);
				}
				messageMore.remove();
			}
			currentMessage.remove();
		}
		if (this.messageBox.find(".message").length === 0) {
			this.box.hide();
			this.enpty.show();
		}
		$("ul.message:first", currentGroup).addClass("first");
	},

	accept: function (e) {
		var msgId = this.getMessageId(e);
		if ($(e.currentTarget).prev(".limit").length === 0) {
			if ($("#" + msgId).attr("acceptGiftLimit") == 1) {
				this.acceptableGiftLeft --;
				if (this.acceptableGiftLeft <= 0) {
					this.appearError(msgId, {errorMsg: this.limitGiftMsg});
					return;
				}
			}
			if ($("#" + msgId).attr("joinLeagueLimit") == 1) {
				this.appearError(msgId, {errorMsg: this.limitLeagueMsg});
				return;
			}
			this.readMessage("accept", msgId);
			this.deleteRequest(e);
		}
	},

	ignore: function (e) {
		var msgId = this.getMessageId(e);
		this.readMessage("ignore", msgId);
		this.deleteRequest(e);
	},

	deleteRequest: function(e) {
		var token = this.getToken(e);
		if (token) {
			window.social.deleteRequest(myApp.userId, token);
		}
	},

	appearError: function(messageId, data) {
		var messageEl = $("#" + messageId);
		var limit = this.limitTmpl.tmpl(data).prependTo(messageEl.find(".btnAccept"));
		messageEl.find(".btnAccept .accept").unbind("click").removeClass("btnNormal").addClass("btnNormalInactive");
		limit.fadeIn("fast");
		messageEl.delegate("a", "mouseenter", this.proxy(this.toggleLimit));
		messageEl.delegate("a", "mouseleave", this.proxy(this.toggleLimit));
	},

	toggleLimit: function(e) {
		if (e.type === "mouseleave") {
			$(e.currentTarget).prev().fadeOut("fast");
		}
		else {
			$(e.currentTarget).prev().fadeIn("fast");
		}
	},

	readMessage: function (type, messageId) {
		this.popMessage(messageId);
		this.jscroll();

		myApp.reduceMsgCount();
		this.messageQueue[messageId] = type;
	},

	toggleIgnore: function (e) {
		var messageEl = $(e.currentTarget);
		while (!messageEl.hasClass("message")) {
			messageEl = messageEl.parent();
		}
		$(".ignore", messageEl).toggle();

	},

	getToken: function(e) {
		var messageEl = $(e.currentTarget);
		while (!messageEl.hasClass("message")) {
			messageEl = messageEl.parent();
		}
		return messageEl.attr("token");
	},

	getMessageId: function (e) {
		var messageEl = $(e.currentTarget);
		while (!messageEl.hasClass("message")) {
			messageEl = messageEl.parent();
		}
		return messageEl.attr("id");
	}
});

var Store = Spine.Controller.create({

	buy: function(productType, productId, flashCallback) {
		myApp.showShutdown(); myApp.getMovie()[flashCallback](false); return false;

		$.post(this.orderUri, {
			method: "create_an_order",
			signed_request: myApp.fbSigned,
			package_id: productId,
			type: productType
		}, this.proxy(function(response) {
			if (response.error) {
				myApp.getMovie()["popupError"]();
			}
			else {
				var packageUrl = myApp.getPackageUrl(productId, false, false, productType);
				window.social.lcBuy(response.request_id, packageUrl, $.proxy(this.orderCallback, this, response.request_id, flashCallback));
			}
		}), "json");
	
	},

	orderCallback: function(requestId, flashCallback, data) {
		if (data && !data.error_code) {
			var params = data;
			params.method = "settle_an_order";
			$.post(this.orderUri, {
				method: "settle_an_order",
				payment_id: data.payment_id,
				order_signed_request: data.signed_request,
				signed_request: myApp.fbSigned
			}, this.proxy(function(response) {
				myApp.getMovie()[flashCallback](true);
			}), "json");
		}
		else {
			$.post(this.orderUri, {
				method: "cancel_an_order",
				request_id: requestId,
				signed_request: myApp.fbSigned
			});
			myApp.getMovie()[flashCallback](false);
		}
	}

});

var MobilePayment = Spine.Controller.create({
	elements: {
		"script#regionTmpl": "regionTmpl",
		"script#priceTmpl": "priceTmpl",
		"script#errorTmpl": "errorTmpl",
		"script#loadingTmpl": "loadingTmpl",
		".header h3.choicePackage": "packageTooltip",
		".header h3.choiceRegion": "regionTooltip",
		".foot a": "submitBtn",
		"ul": "priceBoxEl"

	},

	events: {
		"hidden": "_hidden",
		"click .foot a": "place"
	},

	init: function() {
		this.paymentable = false;
	},

	show: function() {
		if (!this.paymentable) {
			this.render(this.loadingTmpl.tmpl(), false);
			social.getMobilePricePoints(this.proxy(this.mobilePriceBind));
		}
		else {
			this.renderRegion();
		}
		myApp.payment.el.modal("hide");
		this.el.modal("show");
	},

	_hidden: function() {
		this.code = "";
		this.regionTooltip.stop();
		this.packageTooltip.stop();
		myApp.payment.el.modal("show");
	},

	place: function() {
		if (this.code) {
			var product = this.$("input:radio[name=pricePointId]:checked");
			if (product.length > 0) {
				var pricePointId = product.attr("id");
				var quantity = product.val();
				var packageUrl = myApp.getPackageUrl(this.mobilePackage._id);
				FB.ui({
					method: 'pay',
					action: 'purchaseitem',
					product: packageUrl,
					quantity: quantity,
					quantity_min: 1,
					quantity_max: quantity,
					pricepoint_id: pricePointId
				}, this.proxy(function(data) {
					if (!data.error_code) {
						var params = data;
						params.method = 'settle_an_order';
						params.order_signed_request = params.signed_request;
						params.signed_request = myApp.fbSigned;

						$.post(this.lcOrderUri, params, this.proxy(function(response) {
							myApp.getMovie().updateUbiCredit(quantity);
						}), 'json');
					}
				}));  
			}
			else {
				this.packageTooltip.stop();
				this.packageTooltip.fadeOut("Fast");
				this.packageTooltip.fadeIn("Fast");
			}
		}
		else {
			var regionEl = this.$("#mobileRegion");
			if (regionEl) {
				this.code = regionEl.val();
				if (this.code) {
					this.renderPrice();
				}
				else {
					this.regionTooltip.stop();
					this.regionTooltip.fadeOut("Fast");
					this.regionTooltip.fadeIn("Fast");
				}
			}
			else {
				this.renderRegion();
			}
		}
	},

	renderRegion: function() {
		var codes = {
			AT: "Austria",
			BE:	"Belgium",	
			DE:	"Germany", 	
			ES:	"Spain",
			FI:	"Finland",
			FR:	"France",
			GR:	"Greece",	
			IE:	"Ireland", 
			IT:	"Italy",
			NL:	"Netherlands",
			PT: "Portugal"
		};
		
		var regionNames = {};
		for (var i=0; i < this.pricepoints.length; i++) {
			var c = this.pricepoints[i]["country"];
			if (codes[c]) {
				regionNames[c] = codes[c];
			}
			else {
				regionNames[c] = c;
			}
		}
		var len = $.map(regionNames, function(n, i) { return i;}).length;
		if (len === 1) {
			this.code = $.map(regionNames, function(n, i) { return i;})[0];
			this.renderPrice();
		}
		else {
			this.packageTooltip.stop();
			this.packageTooltip.hide();
			this.regionTooltip.show();
			this.render(this.regionTmpl.tmpl({regions: regionNames}), true);
		}
		
	},

	renderPrice: function() {
		var prices = [];
		var packageGems = parseFloat(this.mobilePackage.baseGems);
		var len = 0;
		$.each(this.pricepoints, this.proxy(function(j, p) {
			if (p.currency === this.rate.currency && this.code === p.country) {
				len++;
			}
		}));
		for (var i=0; i < this.pricepoints.length; i++) {
			var pricepoint = this.pricepoints[i];
			if (pricepoint.currency === this.rate.currency && this.code === pricepoint.country) {
				if (len > 20) {
					var point = Math.ceil(len / 18);
					if (i !== 0 && i !== (this.pricepoints.length - 1)) {
						if ((i%point) !== 0) {
							continue;
						}
					}
				}
				prices[this.pricepoints.length - i - 1] = {
					symbol: this.rate.symbol,
					currency: this.rate.currency,
					price: pricepoint.payer_amount,
					gems: Math.floor((parseFloat(pricepoint.payer_amount) / parseFloat(this.rate.price)) * packageGems),
					pricepoint_id: pricepoint.pricepoint_id
				};
			}
		}
		this.regionTooltip.stop();
		this.regionTooltip.hide();
		this.packageTooltip.show();
		this.render(this.priceTmpl.tmpl(prices), true);
	},

	mobilePriceBind: function(data) {
		if (!data.error) {
			this.rate = this.getRate(data.payment_mobile_pricepoints.user_currency);
			this.pricepoints = data.payment_mobile_pricepoints.pricepoints;
			if (this.rate && this.pricepoints.length > 0) {
				this.renderRegion();
			}
			else {
				this.render(this.errorTmpl.tmpl(), false);
			}
		}
		else {
			this.render(this.errorTmpl.tmpl(), false);
		}
	},

	render: function(html, paymentable) {
		if (paymentable) {
			$(this.submitBtn).css("display", "inline-block");
		}
		else {
			$(this.submitBtn).hide();
			$(this.packageTooltip).hide();
			$(this.regionTooltip).hide();
		}
		this.paymentable = paymentable;
		
		this.priceBoxEl.empty();
		$(html).appendTo(this.priceBoxEl);
	},

	getRate: function(currency) {
		var rate = null;
		var currencies = this.mobilePackage.currencies;
		for (var i in currencies) {
			if (currencies[i].currency === currency) {
				rate = currencies[i];
			}
		}
		return rate;
	}
});

var Payment = Spine.Controller.create({
	elements: {
		".best": "bestValue",
		"#sale_timer": "timerEl",
		".on_sale": "onSaleEl",
		".no_sale": "noSaleEl"
	},
	events: {
		"click ul li a.buy": "placeOrder",
		"click .giftCard": "redeem",
		"click .earnGemBg #earnGem": "earnGem",
		"click .mobile": "showMobilePayment"
	},

	earnGem: function() {
		this.el.modal("hide");
		tp_earn(true);
	},

	showMobilePayment: function() {
		if (!myApp.mobilePayment) {
			myApp.mobilePayment = new MobilePayment({
				lcOrderUri: this.lcOrderUri,
				el: $("#mobilePayment"),
				mobilePackage: myApp.mobilePackage
			});
		}
		myApp.mobilePayment.show();
	},

	redeem: function() {
		FB.ui({
			method: 'pay',
			action: 'redeem'
		}, this.proxy(function(data) {
			if (!data.error_code) {
				var params = data;
				params.method = 'settle_an_order';
				params.order_signed_request = params.signed_request;
				params.signed_request = myApp.fbSigned;

				$.post(this.lcOrderUri, params, this.proxy(function(response) {
					myApp.getMovie().updateUbiCredit(response.itemQuantity);
				}), 'json');
			}
		}));  
	},

	buy: function (e) {
		var itemId = $(e.currentTarget).parents("li:first").attr("itemId");
		var increaseCredit = $(e.currentTarget).parents("li:first").attr("credit");
		window.social.buy(itemId, function () {
			window.myApp.getMovie().updateUbiCredit(increaseCredit);
		});
	},

	placeOrder: function (e) {
		myApp.showShutdown(); return false;

		var itemId = $(e.currentTarget).parents("li:first").attr("itemId");
		var increaseCredit = $(e.currentTarget).parents("li:first").attr("credit");

		$.post(this.lcOrderUri, {
			method: "create_an_order",
			signed_request: myApp.fbSigned,
			package_id: itemId
		}, $.proxy(this.toLCBuy, this, increaseCredit), "json");
	},

	toLCBuy: function(increaseCredit, response) {
		var packageUrl = myApp.getPackageUrl(response.package_id, response.discount, this.country);
		window.social.lcBuy(response.request_id, packageUrl, $.proxy(this.lcOrderCallback, this, response.request_id, increaseCredit));
	},

	lcOrderCallback: function(requestId, increaseCredit, data) {
		if (data && !data.error_code) {
			var params = data;
			params.method = "settle_an_order";
			$.post(this.lcOrderUri, {
				method: "settle_an_order",
				payment_id: data.payment_id,
				order_signed_request: data.signed_request,
				signed_request: myApp.fbSigned
			}, this.proxy(function(response) {
				myApp.getMovie().updateUbiCredit(increaseCredit);
			}), "json");
		}
		else {
			$.post(this.lcOrderUri, {
				method: "cancel_an_order",
				request_id: requestId,
				signed_request: myApp.fbSigned
			});
		}
	},

	show: function () {
		this.el.modal("show");

		// gem sale timer
		if (this.timerEl && this.timerEl.length > 0 && !this.tickHandler) {
			this.endDate = Date.parseW3C(this.timerEl.attr('endDate'));
			if (this.endDate) this.tickHandler = setInterval(this.proxy(this.tick), 1000);
		}
	},

	tick: function() {
		var diff = this.endDate - Date.serverNow();
		diff = diff < 0 ? 0 : diff;
		if (this.timerEl) this.timerEl.text(this.getCountdown(diff));
		if (diff > 0) {
			if (this.onSaleEl) this.onSaleEl.show();
			if (this.noSaleEl) this.noSaleEl.hide();
		}
		else {
			if (this.onSaleEl) this.onSaleEl.hide();
			if (this.noSaleEl) this.noSaleEl.show();
		}
	},
	
	getCountdown: function(millis) {
		var days = Math.floor(millis / 864e5),
			hours = Math.floor((millis % 864e5) / 36e5),
			mins = Math.floor((millis % 36e5) / 6e4),
			secs = Math.floor((millis % 6e4) / 1000);
		var txt = '';
		txt += days > 0 ? days + ':' : '';
		txt += hours > 0 ? String.paddy(hours, 2) + ':' : '';		
		txt += String.paddy(mins, 2) + ':' + String.paddy(secs, 2);
		return txt;
	}

});

var LikePlugIn = Spine.Controller.create({
	hide: function() {
		this.el.css({top: '-1000px'});
	}
});

var Shutdown = Spine.Controller.create({
	elements: {
		".close": "closeBtn"
	},
	events: {
		"click .close": "hide"
	},

	show: function () {
		this.el.modal("show");
	},

	hide: function () {
		this.el.modal("hide");
	}
});

var Redeem = Spine.Controller.create({
	elements: {
		".code": "codeVal",
		"#input_form input": "inputEl",
		"#info_text": "infoText",
		"#notice p": "notice",
		"#signed_request": "signedRequest",
		".submit": "submit",
		".close": "closeBtn",
		"#placeholder": "placeholderEl",
		"#error_text": "errorText"
	},

	events: {
		"click #input_form .submit": "submitForm",
		"focus #input_form input": "inputFocus",
		"blur #input_form input": "inputBlur",
		"click .close": "clearData"
	},

	show: function () {
		this.el.modal("show");
	},

	hide: function () {
		this.el.modal("hide");
	},

	checkCode: function () {
		var redeemCode = $(this.codeVal).val();
		redeemCode = redeemCode.replace(/\s+/g, '');
		var reg = /^([a-zA-Z0-9]{4}\-){3}([a-zA-Z0-9]{4})$/;

		if (!reg.test(redeemCode)) {
			return false;
		}
		else {
			return true;
		}
	},

	inputFocus: function () {
		if ($(this.inputEl).hasClass('placeholder')) {
			$(this.inputEl).val('');
		}
		$(this.inputEl).removeClass('placeholder');
	},

	inputBlur: function () {
		if (!$(this.inputEl).val()) {
			$(this.inputEl).addClass('placeholder');
			$(this.inputEl).val($(this.placeholderEl).val());
		}
	},

	showError: function () {
		$(this.inputEl).addClass('error');
		$(this.infoText).html($(this.errorText).val());
		$(this.notice).show();
	},

	hideError: function () {
		$(this.inputEl).removeClass('error');
		$(this.infoText).html('');
		$(this.notice).hide();
	},

	clearData: function () {
		$(this.inputEl).val('');
		this.inputBlur();
		this.hideError();
	},

	submitForm: function () {
		$(this.notice).hide();

		if(!this.checkCode()){
			this.showError();
			return false;
		}

		$(this.submit).unbind('click');
		var url = 'redeemCode.php';
		var param = {
			redeem_code: $(this.codeVal).val(),
			signed_request: window.myApp.fbSigned,
			ts: (new Date()).valueOf()
		};
		var _this = this;
		$.post(url, param, function(data){
			if (data.msg == 'Success') {
				$(_this.inputEl).val('');
				_this.inputBlur();
				window.myApp.showRedeemGift(data.data);
			}
			else {
				$(_this.infoText).html(data.msg);
				$(_this.notice).show();
				$(_this.submit).bind('click', this.submitForm);
			}
		}, "json");
		return true;
	}
});

var RedeemGift = Spine.Controller.create({
	elements: {
		".play": "playButton",
		".giftPic >img": "giftImg",
		"#name span": "nameEl",
		"#amount span": "amountEl",
		".text p": "descripEl"
	},

	events: {
		"click .play": "loadGame"
	},

	show: function () {
		this.el.modal("show");
	},

	showGiftPic: function (url) {
		$(this.giftImg).attr("src", url);
	},

	showGiftName: function (name) {
		$(this.nameEl).html(name);
	},

	showGiftAmount: function (amount) {
		$(this.amountEl).html('X ' + amount);
	},

	showTexts: function (text) {
		$(this.descripEl).html(text);
	},

	getGiftDetail: function (gift) {
		this.showGiftPic(gift.iconUri);
		this.showGiftName(gift.name);
		this.showGiftAmount(gift.amount);
		this.showTexts(gift.text);
	},

	loadGame: function () {
		this.el.modal("hide");
	}
});

var Vip = Spine.Controller.create({
	subscribe: function(callback, info) {
		myApp.showShutdown(); return false;

		"use strict";
		var _this = this.updateInfo(info);
		this.getUI('subscribe').show(function() {
			social.subscription.subscribe(function(result) {
				if (!result.error_code) {
					_this.getUI('subscribe_ok').show(function(share) {
						myApp.getMovie()[callback]();
						share && social.post(myApp.userId, info.share);
					}, info);
				}
			}, myApp.getSubscriptionUrl(info._id));
		}, info);
	},

	modify: function(callback, info) {
		"use strict";
		social.subscription.settle(function(result) {
			if (!result.error_code) {
				myApp.getMovie()[callback]();
			}
		});
	},

	upgrade: function(callback, info) {
        myApp.showShutdown(); return false;

		"use strict";
		var _this = this.updateInfo(info);
		this.getUI('subscribe').show(function() {
			social.subscription.upgrade(function(result) {
				if (!result.error_code) {
					_this.getUI('subscribe_ok').show(function(share) {
						myApp.getMovie()[callback]();
						share && social.post(myApp.userId, info.share);
					}, info);
				}
			}, myApp.getSubscriptionUrl(info._id));
		}, info);
	},

	cancel: function(callback, info) {
		"use strict";
		var _this = this.updateInfo(info);
		this.getUI('cancel').show(function() {
			social.subscription.cancel(function(result) {
				if (!result.error_code) {
					_this.getUI('cancel_ok').show(function() {
						myApp.getMovie()[callback]();
					}, info);
				}
			});
		}, info);
	},

	reactive: function(callback, info) {
        myApp.showShutdown(); return false;

		"use strict";
		var _this = this.updateInfo(info);
		this.getUI('subscribe').show(function() {
			social.subscription.reactive(function(result) {
				if (!result.error_code) {
					_this.getUI('subscribe_ok').show(function() {
						myApp.getMovie()[callback]();
					}, info);
				}
			});
		}, info);
	},

	getUI: function(name) {
		"use strict";
		this._ui = this._ui || {};
		this._ui[name] = this._ui[name] || (new VipUi({el: '#vip_' + name}));
		return this._ui[name];
	},

	updateInfo: function(info) {
		"use strict";
		var vipEndDate = new Date(myApp.vipEndDate);
		info.date = vipEndDate.toLocaleDateString();
		info.days = Math.round((vipEndDate - Date.now()) / 86400000);
		return this;
	}
});

var VipUi = Spine.Controller.create({
	elements: {
		'.vip-item .info .title': 'title',
		'.vip-item .info .footnote .left': 'description',
		'.price .value': 'price',
		'.price .currency': 'currency',
		'.vip-next-date': 'date',
		'.vip-rest-days': 'days'
	},

	events: {
		"click .ok": "_ok",
		"click .share": "_share",
		"click .cancel": "_cancel",
		"hide": "_hide"
	},

	show: function(callback, info) {
		"use strict";
		this._callback = callback;
		for (var i in info) {
			if (i in this) {
				$(this[i]).html(info[i]);
			}
		}
		this.el.modal('show');
	},

	_ok: function() {
		"use strict";
		this._callback();
		this._callback = null;
		this.el.modal('hide');
	},

	_share: function() {
		"use strict";
		this._callback(true);
		this._callback = null;
		this.el.modal('hide');
	},

	_cancel: function() {
		"use strict";
		this._callback = null;
		this.el.modal('hide');
	},

	_hide: function() {
		"use strict";
		if (this._callback && $('.close', this.el).hasClass('ok')) {
			this._callback();
			this._callback = null;
		}
	}
});

var App = Spine.Controller.create({
	el: $("body"),

	elements: {
		"#topMenu": "headerEl",
		"#topMenu .popup": "menus",
		"#topMenu #btnPlay": "playMenu",
		"#topMenu #locale": "frmLocale",
		"#topMenu .messageMenu font": "messageCountEl",
		"#messageCenter": "messageCenterEl",
		"#payment": "paymentEl",
		"#bannerTmpl": "bannerTmpl",
		"#redeem": "redeemEl",
		"#shutdown": "shutdownEl",
		"#banner": "bannerContentEl",
		"#like_plug":"likePlugEl",
		"#redeem_gift":"redeemGiftEl",
		".pop-backdrop":"popBackEl"
	},

	events: {
		"click #topMenu .popup": "showPopup",
		"click #topMenu .likePlugIn": "showLikePopUp",
		"click #topMenu .paymentMenu": "showMenuPayment",
		"click #topMenu .redeemMenu": "showRedeem",
		"click #topMenu .messageMenu": "showMessages",
		"click .languageMenu .button": "toggleLanguage",
		"click #locale ul li input": "switchLanguage",
		"click #like_plug .cboxClose": "checkForLike"
	},

	init: function () {
		// didn't allow without iframe
		if (top.location == location) {
			top.location.href = this.gameUri + "/" + location.search;
		}

		this.movieReady = false;
		this.syncNeighbor();

		if (this.displayMessage) {
			this.showMessages();
		}

		$(window).bind("resize", this.proxy(this.bodyResize));
		this.store = new Store({
			orderUri: this.lcOrderUri,
			country: this.paymentCountry
		});
		
		// tracking top menu
		$("#topMenu a").click(function(e){
			var btnId = (this.type) ? this.type : $(this).attr('class').replace('button ', '');
			if (window._gaq) {
				_gaq.push(['_trackEvent', 'TopTab', btnId]);
			}
		});		
	},

	bodyResize: function() {
		if (!this.frmLocale.is(":hidden")) {
			this.frmLocale.hide();
			this.headerEl.css({overflow: "hidden"});
		}
	},

	refresh: function() {
		top.location = this.containerUri;
	},

	getPackageUrl: function(packageId, discount, country, type) {
		var uri = this.gameOriginUri + "package.php?package=" + packageId;
		var fbLocal = myApp.locale;
		if (fbLocal === "ar_AE") {
			fbLocal = "ar_AR";
		}
		if (country) {
			uri += "&country=" + country;
		}
		uri += "&locale=" + fbLocal;
		if (discount) {
			uri += "&discount=" + discount;
		}
		if (type) {
			uri += "&type=" + type;
		}
		return this.getUrl(uri);
	},

	getSubscriptionUrl: function(vipId) {
		"use strict";
		var uri = this.gameOriginUri + "subscription.php?i=" + vipId;
		uri += '&l=' + this.locale + '&c=' + this.paymentCountry;
		return this.getUrl(uri);
	},

	getWallPostUrl: function(wallPost) {
		var uri = this.gameUri + "/opengraph.php?opengraph=" + wallPost._id;
		if (wallPost.objectId) {
			uri = uri + "&object_id=" + wallPost.objectId;
		}
		return this.getUrl(uri);
	},

	gameFeed: function(wallPostId, objectId, receiver, callback) {
		$.post(this.socialUri, {
			signed_request: this.fbSigned,
			type: "gameFeed",
			wallPostId: wallPostId,
			objectId: objectId,
			to: receiver,
			ts: (new Date()).valueOf()
		}, this.proxy(function (rest) {
			callback && callback(rest);
		}), "json");
	},

	getUrl: function(uri) {
		if (uri.indexOf("http") !== 0) {
			if (uri.indexOf('ctu-sns-dev01.ubisoft.com') > 0) {
				uri = 'http:' + uri;
			}
			else {
				uri = location.protocol + uri;
			}
		}
		return uri;
	},

	displayBanner: function() {
		$.post(this.socialUri + "?type=getBanner", {
			signed_request: this.fbSigned,
			ts: (new Date()).valueOf()
		}, this.proxy(function(banners) {
			if (banners) {
				var thisMovie = this.getMovie();
				for (var i in banners) {
					var banner = banners[i];
					var bannerEl = this.bannerTmpl.tmpl(banner);
					if (banner.buttonAction) {
						bannerEl.addClass("canClick")
					}
					bannerEl.on("click", function(e) {
						var index = $(e.currentTarget).attr("index");
						var b = banners[index];
						if (b.buttonAction) {
							var action = b.buttonAction;
							var param = b.buttonActionParams || "";
							if (myApp[action]) {
								var ret = (param === "") ? myApp[action]() : myApp[action](param);
							}
							else {
								var ret = (param === "") ? thisMovie[action]() : thisMovie[action](param);
							}
						}
						if (window._gaq) {
							_gaq.push(['_trackEvent', 'Banner', b._id]);
						}
						if (window._utcq) {
							_utcq.push(['client_event', 'click', 'banner_' + b._id, 1]);
						}
					});
					bannerEl.appendTo(this.bannerContentEl);
				}
				this.bannerContentEl.addClass("fixHeight").find("img:first").addClass("first");
			}
		}), "json");
	},

	flashReady: function() {
		this.movieReady = true;
		this.displayBanner();
	},

	askEmail: function() {
		$.post(this.socialUri + "?type=hasEmail", {
			signed_request: this.fbSigned,
			ts: (new Date()).valueOf()
		}, this.proxy(function(response) {
			if (!response.email) {
				social.askPermission("email", this.proxy(this.updateEmail));
			}
		}), "json");
	},

	updateEmail: function() {
		var updateEmailUri = this.socialUri + "?type=updateEmail";
		$.post(updateEmailUri, {"signed_request": this.fbSigned, ts: (new Date()).valueOf()});
	},


	syncNeighbor: function() {
		var syncNeighborUri = this.socialUri + "?type=syncNeighbor";
		$.post(syncNeighborUri, {"signed_request": this.fbSigned, ts: (new Date()).valueOf()});
	},

	updateMsgCount: function(count) {
		this.messageCountEl.text(count);
		if (count > 0) {
			this.messageCountEl.show("fast");
		}
		else {
			this.messageCountEl.hide("fast");
		}
	},


	reduceMsgCount: function() {
		var count = parseInt(this.messageCountEl.text()) || 0;
		this.updateMsgCount(--count);
	},

	switchLanguage: function (e) {
		if ($(e.currentTarget).val() !== this.locale) {
			this.frmLocale.submit();
		}
	},

	highlightPlay: function () {
		this.menus.removeClass("active");
		this.playMenu.addClass("active");
	},

	showPopup: function (e) {
		if (this.movieReady) {
			var link = $(e.currentTarget);
			if (link.prop("tagName") === "SPAN") {
				link = $(link).parent();
			}
			if (!link.hasClass("active")) {
				this.menus.removeClass("active");
				link.addClass("active");
				var type = link.attr("type");
				switch (type) {
					case "invite":
						this.showInvitePopup();
						break;
					case "gift":
						this.showGiftPopup();
						break;
					case "play":
						this.playGame();
						break;
				}
			}
		}
	},

	toggleLanguage: function () {
		if (this.frmLocale.is(":hidden")) {
			this.headerEl.css({overflow: "visible"});
		}
		this.frmLocale.slideToggle("fast");
		if (this.frmLocale.is(":hidden")) {
			this.headerEl.css({overflow: "hidden"});
		}
	},
	
	showShutdown: function () {
		if (!this.shutdown) {
			this.shutdown = new Shutdown({el: this.shutdownEl});
		}
		this.shutdown.show();
	},

	showRedeem: function () {
		if (!this.redeem) {
			this.redeem = new Redeem({el: this.redeemEl});
		}
		this.redeem.show();
	},

	showMenuPayment: function () {
		myApp.showShutdown(); return false;

		this.showPayment();
	},

	showPayment: function (flashSrc) {
		myApp.showShutdown(); return false;

		if (!this.payment) {
			this.payment = new Payment({
				el: this.paymentEl,
				lcOrderUri: this.lcOrderUri,
				country: this.paymentCountry
			});
			this.payment.show();
		}
		else {
			this.payment.show();
		}
		flashSrc ? _utcq.push(['client_event', 'click', flashSrc, 1]) : _utcq.push(['client_event', 'click', 'main_payment', 1]);

	},

	showMessages: function () {
		if (this.messageShown !== true) {
			this.messageShown = true;
			$.post(this.socialUri, {signed_request: this.fbSigned, type: "messages", ts: (new Date()).valueOf()}, this.proxy(function (res) {
				if (!this.messageCenter) {
					this.updateMsgCount(res.count);
					this.messageCenter = new MessageCenter({
						el: this.messageCenterEl,
						datasource: res.data,
						fbSigned: this.fbSigned,
						socialUri: this.socialUri,
						acceptableGiftLeft: this.acceptableGiftLeft,
						limitGiftMsg: this.limitGiftMsg,
						limitLeagueMsg: this.limitLeagueMsg
					});
				}
				else {
					this.messageCenter.setDatasource(res.data, res.count);
				}
				this.messageCenter.show();
			}), "json");
		}
	},

	showGiftPopup: function () {
		this.getMovie() && this.getMovie().showGiftPopup();
	},

	playGame: function () {
		this.getMovie() && this.getMovie().playGame();
	},

	showInvitePopup: function () {
		this.getMovie() && this.getMovie().showInvitePopup();
	},

	openWebsite: function (url) {
		window.open(url);
	},

	maintenance: function (hint) {
		switch (hint) {
			case 'refresh':
				this.refreshAll();
				break;
		}
	},

	refreshAll: function () {
		top.location = this.containerUri;
	},

	getMovie: function () {
		if (navigator.appName.indexOf("Microsoft") != -1) {
			return window["sco2"];
		} else {
			return document["sco2"];
		}
	},

	showLikePopUp: function (title, locale, pageUrl, pageId, flashCallback) {
		var fanPage = "//www.facebook.com/plugins/likebox.php?locale="+ locale + "&href=" + location.protocol + "//" + pageUrl + "&width=460&colorscheme=light&show_faces=true&show_border=false&stream=false&header=false&height=182";
		$("#cboxTitle").html(title);
		$(".cboxIframe").attr('src', fanPage);

		this.pageId = pageId;
		this.likeCallback = flashCallback;
	},

	checkForLike: function () {
		$(this.popBackEl).hide();
		this.likeEl = this.$("#pop_up #like_plug");
		this.like = new LikePlugIn({el: this.likeEl});

		this.like.hide();
		window.social.checkLike(this.pageId, this.likeCallback);
	},

	showRedeemGift: function (gift) {
		this.redeem.hide();
		if (gift.detail.increaseCredits) {
			window.myApp.getMovie().updateUbiCredit(gift.detail.increaseCredits);
		}
		(myApp.getMovie()) && (myApp.getMovie())["pushUpdate"]();

		if (!this.redeemGift) {
			this.redeemGift = new RedeemGift({el: this.redeemGiftEl});
		}

		this.redeemGift.getGiftDetail(gift.detail);
		this.redeemGift.show();
	},

	saveLog: function (dump) {
		// disable same dump
		if (this.lastDump && this.lastDump == dump) {
			return false;
		}
		this.lastDump = dump;

		var url = 'clientLog.php';
		var param = {
			'signed_request': this.fbSigned,
			'dump': dump
		};
		$.post(url, param, function(ret){
		});
	},

	getVip: function () {
		"use strict";
		this._vip = this._vip || new Vip();
		return this._vip;
	}
});

function mainSwfEmbededCallback(statusObj) {
	if (!statusObj || !statusObj.success) {
		return false;
	}
	// start
	var swfObj = statusObj.ref;
	var mouseWheelCallback = function (evt) {
		if (!evt) evt = window.event;
		// calc delta by browser
		var delta = 0;
		if (evt.wheelDelta) {
			delta = evt.wheelDelta / 120;
			if (window.opera) {
				delta = -delta;
			}
		} else if (evt.detail) {
			delta = -evt.detail * 3;
		}

		// call main swf mouse wheel event
		var movie = myApp.getMovie();
		if (!movie) movie = this;
		movie && movie.handleMouseWheel && movie.handleMouseWheel(delta);

		// stop defualt event
		if (evt.stopPropagation) {
			evt.stopPropagation();
		}
		else {
			// fix for IE6-8
			evt.cancelBubble = true;
			evt.returnValue = false;
		}

		if (evt.preventDefault) {
			evt.preventDefault();
		}
	};

	// attach event by browser
	if (swfObj) {
		if (swfObj.addEventListener) {
			swfObj.addEventListener("DOMMouseScroll", mouseWheelCallback, false);
			swfObj.addEventListener("mousewheel", mouseWheelCallback, false);
		} else {
			if (swfObj.attachEvent) {
				swfObj.attachEvent("onmousewheel", mouseWheelCallback)
			}
		}
	}
}

