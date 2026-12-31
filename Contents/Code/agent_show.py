# -*- coding: utf-8 -*-
import time
from .agent_base import AgentBase
from .module_ktv import ModuleKtv
from .module_ftv import ModuleFtv
from .module_yaml_show import ModuleYamlShow
from .local_tv_extras import update as local_tv_extras_update

Locale = Locale # type: Framework.api.localekit.LocaleKit
Log = Log # type: Framework.api.logkit.LogKit
MetadataSearchResult = MetadataSearchResult # type: Framework.objects.MetadataSearchResult
Agent = Agent # type: Framework.api.agentkit.AgentKit


class AgentShow(Agent.TV_Shows):
    name = "SJVA 설정"
    languages = [Locale.Language.Korean]
    primary_provider = True
    accepts_from = ['com.plexapp.agents.localmedia', 'com.plexapp.agents.localmediapatch', 'com.plexapp.agents.xbmcnfo']
    contributes_to = ['com.plexapp.agents.xbmcnfo']

    instance_list = {
        'K' : ModuleKtv(),
        'F' : ModuleFtv(),
        'Y' : ModuleYamlShow(),
    }

    def search(self, results, media, lang, manual):
        key = AgentBase.get_key(media)
        Log('Key : %s', key)
        if manual and isinstance(media.show, (str, unicode)):
            code = AgentBase.get_code_from_text(media.show)
            if isinstance(code, (str, unicode)) and code.startswith(tuple(AgentBase.site_code_mapping.values())):
                meta = MetadataSearchResult(id=code, name=code, year='', score=150, thumb="", lang=lang)
                results.Append(meta)
                return
        ret = self.instance_list['Y'].search(results, media, lang, manual)
        if ret and not manual:
            return
        if ret == False and key == 'Y' and not manual:
            # 태그에서 읽는 것을 막기 위해 더미로 update타도록..
            # 2022-05-26 tiem.time()이 같을 수 있음..
            results.Append(MetadataSearchResult(id='YD%s'% str(time.time()).replace('.', ''), name=media.title, year='', score=100, thumb='', lang=lang))
            return
        ret = self.instance_list[key].search(results, media, lang, manual)
        if key == 'F':
            if ret == False:
                ret = self.instance_list['K'].search(results, media, lang, manual)


    def update(self, metadata, media, lang):
        Log('update : %s', metadata.id)
        self.instance_list[metadata.id[0]].remove_metadata(metadata, media)
        # 2022-02-06
        # 파일로 된 부가영상이 먼저 나오게 순서 변경
        # Y로 호출할 뿐 모듈은 상관 없음. static function
        if self.instance_list['Y'].is_show_extra(media):
            local_tv_extras_update(metadata, media)

        if metadata.id[0] == 'Y':
            self.instance_list['Y'].update(metadata, media, lang)
            return

        yaml_mod = self.instance_list['Y']
        yaml_enabled = self.instance_list[metadata.id[0]].is_yaml_enabled(media)
        guid_parts = yaml_mod.parse_guid(metadata.guid)

        if yaml_enabled and not guid_parts.get('is_episode'):
            plan = yaml_mod.get_primary_plan(media)
            if plan and plan.get('is_primary'):
                if plan.get('need_remote'):
                    self.instance_list[metadata.id[0]].update(metadata, media, lang, yaml_skip=plan['yaml_skip'])
                yaml_mod.update(
                    metadata, media, lang,
                    is_primary=False,
                    preloaded=(plan['filepath_list'], plan['data']),
                    clean_yaml_media=True,
                    remote_updated=plan['need_remote']
                )
                return
            elif plan is not None:
                self.instance_list[metadata.id[0]].update(metadata, media, lang)
                if plan.get('data') is not None:
                    yaml_mod.update(
                        metadata, media, lang,
                        is_primary=False,
                        preloaded=(plan['filepath_list'], plan['data']),
                        remote_updated=True
                    )
                return

        self.instance_list[metadata.id[0]].update(metadata, media, lang)
        if yaml_enabled:
            yaml_mod.update(metadata, media, lang, is_primary=False, remote_updated=True)




