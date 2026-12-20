<?xml version="1.0"?>
<!-- wrap: золотой эквивалент styles/wrap.sxl (мотив avts: AVT id="{id}", src="{dept}").
     © Корлюков Павел Николаевич (Pavel Karliukou), 2026. -->
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" version="1.0">
  <xsl:output method="xml" omit-xml-declaration="yes" encoding="UTF-8"/>
  <xsl:strip-space elements="*"/>
  <xsl:template match="/">
    <xsl:apply-templates/>
  </xsl:template>
  <xsl:template match="doc" priority="1">
    <items><xsl:apply-templates/></items>
  </xsl:template>
  <xsl:template match="row" priority="1">
    <item id="{id}" src="{dept}">
      <code><xsl:value-of select="code"/></code>
      <who><xsl:value-of select="name"/></who>
    </item>
  </xsl:template>
  <xsl:template match="text()"/>
</xsl:stylesheet>
