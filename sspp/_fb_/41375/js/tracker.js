(function() {
	var push = "push",
		length = "length",
		globalVariable = "_utcq",
		MaxLength = 2000,
		paramKey = 'param';

	var trackingList = new Array();
	var lastFlushTime = new Date().getTime();
	var	maxTrackingCounter = 10;
	var	flushInterval = 2;

	var clientEntrance = function() {
		var _this = this;
		_this.push = function() {
			for (var g = arguments, j = 0; j < g[length]; j++) {
				var currentTracking = new Array();
				for ( var i in g[j]) {
					currentTracking.push(g[j][i]);
				}
				trackingList.push(currentTracking);
			}
		},
		_this.flush = function(isForceFlush) {
			var serverInstance = new server;
			serverInstance.flush(isForceFlush);
		}
	};
	var server = function() {
		var _this = this;
		var isForceFlush = false;
		_this.flush = function(isForceFlush) {
			_this.isForceFlush = isForceFlush;
			_this.canFlush() && _this.callServer();
		},
		_this.canFlush = function() {
			return trackingList[length] > 0 && (_this.isForceFlush || trackingList[length] >= maxTrackingCounter || _this.isTimeEnough());
		},
		_this.callServer = function() {
			var params = '';
			var strs = '';
			var number = 1;
			for (var i = 0; i < trackingList[length]; i++) {
				var currentTracking = _this.parseParams(trackingList[i], number);
				strs = params ?  params + '&' + currentTracking : currentTracking;
				if (params[length] <= MaxLength && (strs[length] >= MaxLength ||　i == trackingList[length] - 1)) {
					_this.call(strs);
					params = '';
					number = 1;
					continue;
				}
				params = strs;
				number ++;
			}
			trackingList = new Array();
		},
		_this.isTimeEnough = function() {
			var currentTime = new Date().getTime();
			return flushInterval <= currentTime - lastFlushTime;
		},
		_this.parseParams = function(tracking, number) {
			var currentTracking = new Array();
			for (var key in tracking) {
				var str  = paramKey + '_' + number + '_' + key + '=' + tracking[key];
				currentTracking.push(str);
			}
			return currentTracking.join('&');
		},
		_this.getCallUrl = function() {
			return baseUrl+'tracker.gif';
		},
		_this.call = function(params) {
			var myApp = window.myApp;
			var tracker = window.tracker;
			var imageUrl = _this.getCallUrl() + '?' + 'lvl=' + tracker.lvl + '&slvl=' + tracker.slvl + '&map=' + tracker.map;
			var m = new Image(1, 1);
			m.src = imageUrl + '&' + params+'&signed_request='+ myApp.fbSigned + '&ts=' + (new Date()).valueOf();
			m.onload = function() {
			}
		}
	};
	var entranceInstance = new clientEntrance;
	var Za = window[globalVariable];
	window[globalVariable] = entranceInstance;
	entranceInstance[push].apply(entranceInstance, Za);

	window.setInterval(function(){
		entranceInstance.flush();
	}, flushInterval * 1000);
})();