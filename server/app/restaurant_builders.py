"""Typed builders for restaurant_catalog.json (A2UI v1.0).

Written by hand in the exact shape `a2ui codegen --lang python` produces, because the
`a2ui` CLI is not published on PyPI yet. Keep in sync with app/catalog/restaurant_catalog.json;
regenerate with the CLI once it is available.
"""

from typing import Literal

from a2ui.builder.v1_0 import Action, ChildList, ComponentBuilderNode, DataBinding, FunctionCall

DynStr = str | DataBinding | FunctionCall


class RestaurantList(ComponentBuilderNode):
    r"""A vertical list of restaurant cards."""

    component: Literal["RestaurantList"] = "RestaurantList"
    children: ChildList


class RestaurantCard(ComponentBuilderNode):
    r"""A tappable restaurant card with photo, rating, address and a Navigate button."""

    component: Literal["RestaurantCard"] = "RestaurantCard"
    restaurantId: DynStr
    name: DynStr
    imageUrl: DynStr
    rating: DynStr
    cuisine: DynStr
    address: DynStr
    lat: DynStr
    lng: DynStr
    action: Action


class RestaurantDetails(ComponentBuilderNode):
    r"""Full details of one restaurant with Navigate and Call buttons."""

    component: Literal["RestaurantDetails"] = "RestaurantDetails"
    restaurantId: DynStr
    name: DynStr
    imageUrl: DynStr
    rating: DynStr
    cuisine: DynStr
    address: DynStr
    lat: DynStr
    lng: DynStr
    priceRange: DynStr
    phone: DynStr
    hours: DynStr
    description: DynStr
    popularDishes: DynStr
