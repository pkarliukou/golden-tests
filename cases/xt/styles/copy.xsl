<?xml version="1.0"?>
<!-- copy: золотой эквивалент styles/copy.sxl (первое правило = приоритет).
     © Корлюков Павел Николаевич (Pavel Karliukou), 2026. -->
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" version="1.0">
  <xsl:output method="xml" omit-xml-declaration="yes" encoding="UTF-8"/>
  <xsl:strip-space elements="*"/>
  <xsl:template match="/">
    <xsl:apply-templates/>
  </xsl:template>
  <xsl:template match="doc" priority="1">
    <out><xsl:apply-templates/></out>
  </xsl:template>
  <xsl:template match="*" priority="0">
    <xsl:element name="{name()}"><xsl:apply-templates/></xsl:element>
  </xsl:template>
  <xsl:template match="text()"><xsl:value-of select="."/></xsl:template>
</xsl:stylesheet>
