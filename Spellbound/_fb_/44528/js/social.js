var Social = Spine.Controller.create({

	post: function(fbUserId, wallPost, to, flashCallback, authRequested) {
		if (typeof(wallPost) !== "object") {
			wallPost = $.parseJSON(wallPost);
		}

		FB.api("me/permissions", "get", null, this.proxy(function(r) {
			var publishActions = false;
			if (r.data && r.data) {
				var data = r.data;
				for (var k in data) {
					if (data[k]['permission'] === 'publish_actions' && data[k]['status'] === 'granted') {
						publishActions = true;
					}
				}
			}
			if (publishActions) {
				if (wallPost.openGraphFeed) {
					this.feed(wallPost, fbUserId);
				}
				if (wallPost.streamPublish) {
					this.publish(wallPost, fbUserId, to);
				}
			}
			else {
				if (!authRequested) {
					FB.login(this.proxy(function (response) {
						this.post(fbUserId, wallPost, to, flashCallback, true);
					}), {scope: 'publish_actions'});
				}
			}
			flashCallback && (myApp.getMovie())[flashCallback](publishActions);
		}));

	},

	feed: function(wallPost, fbUserId) {

		var url = "/me/" + this.fbAppNamespace + ":" + wallPost.verb;
		var datasourceUrl = myApp.getWallPostUrl(wallPost);
		var params = {};
		params[wallPost.object] = datasourceUrl;
		FB.api(url, 'post', params, this.proxy(function(response) {
			if (response.id) {
				_utcq.push(['viral', wallPost._id, wallPost.objectId, 'send', fbUserId, response.id]);
			}
		}));
	},

	publish: function(wallPost, fbUserId, to) {
		var friendId = to ? to : "";
		myApp.gameFeed(wallPost._id, wallPost.objectId, friendId, this.proxy(function(response) {
			if (response.code === 0) {
				_utcq.push(['viral', wallPost._id, wallPost.objectId, 'send', fbUserId, response.data.id]);
			}
			else if (response.code === 1) {
				response.data.method = 'stream.publish';
				FB.ui(response.data, function (r) {
					if (r.post_id) {
						_utcq.push(['viral', wallPost._id, wallPost.objectId, 'send', fbUserId, r.post_id]);
					}
				});
			}
		}));
	},

	getMobilePricePoints: function (callback) {
		var url = "me?fields=payment_mobile_pricepoints&access_token=" + FB.getAccessToken();
		FB.api(url, "get", null, callback);
	},

	beforeUpload: function(flashCallback, authResponse) {
		var accessed = false;
		FB.api("me/permissions", "get", null, this.proxy(function(r) {
			if (r.data && r.data) {
				var data = r.data;
				for (var k in data) {
					if (data[k]['permission'] === 'publish_actions' && data[k]['status'] === 'granted') {
						accessed = true;
					}
				}
			}

			if (!accessed) {
				if (!authResponse) {
					FB.login(this.proxy(function (response) {
						this.beforeUpload(flashCallback, true);
					}), {scope: "publish_actions"});
				}
				else {
					flashCallback && (myApp.getMovie())[flashCallback](accessed, "");
				}
			}
			else {
				var accessToken = FB.getAccessToken();
				var uri = "https://graph.facebook.com/me/photos?access_token=" + accessToken;
				flashCallback && (myApp.getMovie())[flashCallback](accessed, uri);
			}
		}));

	},


	askPermission: function(permission, callback) {
		FB.login(function (response) {
			if (response.authResponse) {
				callback && callback();
			}
		}, {scope: permission});
	},

	request: function(socialUserIds, message, flashCallback) {
		if (socialUserIds.length > 0) {
			FB.ui({
				method: 'apprequests',
				message: message,
				to: socialUserIds
			}, function(response) {
				var response = response;
				if (response === null || response.to === null || response.error_code) {
					response = {request: "", to: null};
				}
				else if (response.to.length !== socialUserIds.length) {
					response.to = socialUserIds
				}
				flashCallback && (myApp.getMovie())[flashCallback](response);
			});
		}
	},

	getProfile: function(userId, flashCallback) {
		var url = "/" + userId;
		FB.api(url, "GET", function(response) {
			flashCallback && (myApp.getMovie())[flashCallback](response);
		});
	},

	deleteRequest: function(socialUserId, requestToken) {
		var requestId = "/" + requestToken + "_" + socialUserId;
		FB.api(requestId, 'DELETE', function(response) {
		});
	},

	buy: function(itemId, callback) {
		FB.ui({
			method: "pay",
			action: "buy_item",
			order_info: {"item_id": itemId}
		}, function(response) {
			if (response.status === "settled" && callback) {
				callback();
			}
		});
	},

	lcBuy: function(requestId, packageUri, callback) {
		FB.ui({
			method: 'pay',
			action: 'purchaseitem',
			product: packageUri,
			request_id: requestId
		}, function(data){
			callback && callback(data);
		});
	},

	checkLike: function(pageId, flashCallback) {
		FB.api({
			method: 'pages.isFan',
			page_id: pageId
		}, function(response) {
			// var isLiked = (response == null || response == 0 || response == false) ? false : true;
			// FIXME: facebook like api bug
			// isLiked = (flashCallback === 'likeCallback') ? true : false;
			// flashCallback && (myApp.getMovie())[flashCallback](isLiked);
		});
		// FIXME: facebook like api bug
		flashCallback && (myApp.getMovie())[flashCallback](true);
	},

	subscription: {
		subscribe: function(callback, product) {
			"use strict";
			FB.ui({
				method: 'pay',
				action: 'create_subscription',
				product: product
			}, function(result) {
				myApp.subscriptionId = result.subscription_id;
				return callback(result);
			})
		},

		modify: function(callback) {
			"use strict";
			FB.ui({
				method: 'pay',
				action: 'modify_subscription',
				subscription_id: myApp.subscriptionId
			}, callback)
		},

		settle: function(callback) {
			"use strict";
			FB.ui({
				method: 'pay',
				action: 'settle_subscription',
				subscription_id: myApp.subscriptionId
			}, callback)
		},

		upgrade: function(callback, product) {
			"use strict";
			FB.ui({
				method: 'pay',
				action: 'change_subscription',
				subscription_id: myApp.subscriptionId,
				product: product
			}, callback)
		},

		cancel: function(callback) {
			"use strict";
			FB.ui({
				method: 'pay',
				action: 'cancel_subscription',
				subscription_id: myApp.subscriptionId
			}, callback)
		},

		reactive: function(callback) {
			"use strict";
			FB.ui({
				method: 'pay',
				action: 'reactivate_subscription',
				subscription_id: myApp.subscriptionId
			}, callback)
		}
	}
});

var TheFormData = function TheFormData() {
	if(window.FormData == undefined) {
		this.processData = true;
		this.contentType = 'application/x-www-form-urlencoded';
		this.enctype = "multipart/form-data";
		this.encoding = "multipart/form-data";
		this.append = function(name, value) {
			this[name] = value == undefined ? "" : value;
			return true;
		}
	} else {
		var formdata = new FormData();
		formdata.processData = false;
		formdata.contentType = false;
		return formdata;
	}
}
