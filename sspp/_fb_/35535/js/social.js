var Social = Spine.Controller.create({

	post: function(fbUserId, wallPost, to, authRequested) {
		if (typeof(wallPost) !== "object") {
			wallPost = $.parseJSON(wallPost);
		}

		FB.api("me/permissions", "get", null, this.proxy(function(r) {
			var publishStream = false;
			var publishActions = false;
			if (r.data && r.data[0]) {
				var permissions = r.data[0];
				for (var k in permissions) {
					var v = permissions[k];
					if (k == "publish_actions" && v == 1) {
						publishActions = true;
					}
					if (k === "publish_stream" && v == 1) {
						publishStream = true;
					}
				}
			}
			if (publishStream && publishActions) {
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
						this.post(fbUserId, wallPost, to, true);
					}), {scope: 'publish_actions, publish_stream'});
				}
			}
		}))
		
	},

	feed: function(wallPost, fbUserId) {
		
		var url = "/me/" + this.fbAppNamespace + ":" + wallPost.verb;
		var datasourceUrl = myApp.getWallPostUrl(wallPost);
		var params = {};
		params[wallPost.object] = datasourceUrl;
		FB.api(url, 'post', params, this.proxy(function(response) {
			if (response.id) {
				_utcq.push(['viral', 'send', fbUserId, response.id]);
			}
		}));
	},

	publish: function(wallPost, fbUserId, to) {
		var friendId = to ? to : "";
		myApp.gameFeed(wallPost._id, wallPost.objectId, friendId, this.proxy(function(response) {
			if (response.code === 0) {
				_utcq.push(['viral', 'send', fbUserId, response.data]);
			}
			else if (response.code === 1) {
				FB.ui(response.data, function (r) {
					if (r.post_id) {
						_utcq.push(['viral', 'send', fbUserId, r.post_id]);
					}
				});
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
				if (response === null || response.to === null) {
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
			var isLiked = (response == null || response == 0 || response == false) ? false : true;
			// FIXME: facebook like api bug
			isLiked = (flashCallback === 'likeCallback') ? true : false;
			flashCallback && (myApp.getMovie())[flashCallback](isLiked);
		});
	}
});
