/**
 * @copyright Ubisoft Entertainment. All Rights Reserved.
 * @package Spellbound
 * @subpackage Faq
 */

$(function () {
	"use strict";

	// Arguments in search string
	var SEARCH = window.location.search;
	var LOCALE = (SEARCH.match(/[?&]l=([a-z]+-[a-z]+)/) || ['-', 'en-us'])[1];
	var VERSION = (SEARCH.match(/[?&]v=(\d+)/) || ['-', '1'])[1];

	// Adjust Facebook page height
	$.ajaxSetup({ cache: true });
	$.getScript('//connect.facebook.net/en_US/all.js', function () {
		FB.init();
		FB.Canvas.setAutoGrow();
	});

	// Load content list
	$.get('data/' + VERSION + '.json', function (json) {
		var DATA_PATH = 'data/' + LOCALE + '/';
		var FAQ_LIST = $.parseJSON(json);
		$.each(FAQ_LIST, function (tabId, tab) {
			// Initialize tab
			$('ul.tabs').append(
				$('<li>')
					.attr('id', tabId)
					.append(
						$('<span>').html(tab.L10n[LOCALE])
					)
			);

			// Initialize panel
			var container = $('<div>')
				.attr('id', 'tab-' + tabId)
				.addClass('panel');
			$('.panels').append(container);

			$.each(tab.titles, function (qaId, qa) {
				container.append(
					// Create question section
					$('<q>')
						.attr('id', tabId + '-' + qaId)
						.html('<hr class="' + qa.icon.q + '"/>' + qa.L10n[LOCALE])
						.click(function () {
							// Toggle answer
							$(this).toggleClass('selected');

							// Load answer content
							var a = $('+blockquote', this);
							if (!a.hasClass('loaded')) {
								(function (a) {
									$.get(DATA_PATH + qaId + '.html', function (html) {
										a.addClass('loaded').append(html);
									});
								})(a);
							}
						}),
					// Create answer section
					$('<blockquote>').html('<hr class="' + qa.icon.a + '"/>')
				);
			});
		});

		var event = 'oninput' in document.documentElement ? 'input' : 'keyup';
		$('#search').on(event, function () {
			// Reset (hide) all answers
			var qs = $('.panel.selected>q').removeClass('selected excluded');
			if (this.value) {
				qs.addClass('excluded');
				var target = this.value.toLowerCase();
				var panel = $('.tabs>.selected').attr('id');
				$.each(FAQ_LIST[panel].titles, function (id, q) {
					if (-1 !== q.L10n[LOCALE].toLowerCase().search(target)) {
						$('#' + panel + '-' + id).removeClass('excluded');
					}
				});
			}
		});

		$('ul.tabs>li')
			.click(function () {
				var panel = $('#tab-' + this.id);

				// Clear search box
				$('#search').val('');

				// Reset (hide) all answers
				$('q', panel).removeClass('selected excluded');

				// Switch tab & panel
				$(panel)
					.add(this)
					.addClass('selected')
					.siblings().removeClass('selected');
			})
			.first().click();

		// Response hash navigate
		$(window).on('hashchange',function () {
			var hash = window.location.hash;
			if (0 < hash.length) {
				var pair = hash.split('-', 2);
				$(pair[0]).click();
				if (2 == pair.length) {
					var offset = $(hash).click().offset();
					offset && window.scrollTo(0, offset.top);
				}
			}
		}).trigger('hashchange');
	});
})
