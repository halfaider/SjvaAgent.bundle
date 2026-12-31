# -*- coding: utf-8 -*-
import os, unicodedata, time, urllib2
from .agent_base import PutRequest
from .module_yaml_base import ModuleYamlBase

Log = Log # type: Framework.api.logkit.LogKit
Datetime = Datetime # Framework.api.utilkit.DatetimeKit
MetadataSearchResult = MetadataSearchResult # type: Framework.objects.MetadataSearchResult
parallelize = parallelize # Framework.api.threadkit._parallelize_decorator
task = task # Framework.api.threadkit._task_decorator
JSON = JSON # type: Framework.api.parsekit.JSONKit
String = String # type: Framework.api.utilkit.StringKit


class ModuleYamlShow(ModuleYamlBase):
    module_name = 'yaml_show'

    def search(self, results, media, lang, manual, **kwargs):
        try:
            filepath = self.get_yaml_filepath(media, 'show')
            Log('YAML : %s', filepath)
            if filepath['show'] is None:
                return False
            data = self.yaml_load(filepath['show'])
            #Log(self.d(data))
            is_primary = self.get(data, 'primary', 'false')
            if is_primary != 'true':
                return False
            timestamp = int(time.time())
            posters = self.get_media_list(data, 'posters')
            thumb = posters[0]['url'] if posters else ''
            code = self.get(data, 'code', 'YS%s' % timestamp)
            if not code.startswith('YS'):
                code = 'YS%s' % code
            meta = MetadataSearchResult(
                id=code,
                name=self.get(data, 'title', u'제목 - %s' % timestamp),
                year=self.get(data, 'year', ''),
                score=100,
                thumb=thumb,
                lang=lang
            )
            summary = self.get(data, 'summary', '')
            meta.summary = summary
            meta.type = "movie"
            results.Append(meta)
            return True
        except Exception as exception:
            Log.Exception(str(exception))
        return False






    # 다른 모듈에서 처리한 이후 있는 값들만 덮어씌움.
    def update(self, metadata, media, lang, is_primary=True, preloaded=None, clean_yaml_media=False, remote_updated=False):
        try:
            if preloaded is not None:
                filepath_list, data = preloaded
            else:
                filepath_list = self.get_yaml_filepath(media, 'show')
                data = None
            Log('YAML show : %s', filepath_list)
            # Y 면 기본적으로 어느정도 세팅한다... YD만 하지 말고
            if is_primary and metadata.id.startswith('Y'):
                metadata.title = media.title
                episode_files = self.get_episode_files(media)
                index_list = [index for index in media.seasons]
                index_list = sorted(index_list)
                for media_season_index in index_list:
                    for media_episode_index in media.seasons[media_season_index].episodes:
                        episode_meta = metadata.seasons[media_season_index].episodes[media_episode_index]
                        epi_media_id = media.seasons[media_season_index].episodes[media_episode_index].id
                        filename = episode_files.get(str(epi_media_id))
                        if filename is None:
                            epi_media = self.my_JSON_ObjectFromURL('http://127.0.0.1:32400/library/metadata/%s' % epi_media_id)
                            #Log(self.d(epi_media))
                            filename = epi_media['MediaContainer']['Metadata'][0]['Media'][0]['Part'][0]['file']
                        episode_meta.title = os.path.splitext(os.path.basename(filename))[0]

            if filepath_list == None or (filepath_list['show'] is None and len(filepath_list['seasons'])  == 0):
                #if metadata.id.startswith('YD'):
                return False

            if data is None:
                data = self.load_merged_data(filepath_list)
                if data is None:
                    return False

            #Log(self.d(data))

            if is_primary:
                metadata.title = self.get(data, 'title', media.title)
                metadata.original_title = self.get(data, 'original_title', metadata.title)
                metadata.title_sort = unicodedata.normalize('NFKD', self.get(data, 'title_sort', metadata.title))
                originally_available_at = self.get(data, 'originally_available_at', None)
                try:
                    if originally_available_at:
                        metadata.originally_available_at = Datetime.ParseDate(originally_available_at).date()
                except Exception as e:
                    Log.Error(str(e))
            else:
                self.set_data(metadata, data, 'title', is_primary)
                self.set_data(metadata, data, 'original_title', is_primary)
                self.set_data(metadata, data, 'title_sort', is_primary)
                self.set_data(metadata, data, 'originally_available_at', is_primary)


            self.set_data(metadata, data, 'studio', is_primary)
            self.set_data(metadata, data, 'content_rating', is_primary)
            self.set_data(metadata, data, 'summary', is_primary)
            self.set_data(metadata, data, 'rating', is_primary)

            self.set_data_list(metadata, data, 'genres', is_primary)
            self.set_data_list(metadata, data, 'collections', is_primary)

            self.set_data_person(metadata, data, 'roles', is_primary)

            image_timeout = self.get_image_timeout()
            self.set_data_media(metadata, data, 'posters', is_primary, clean_if_loaded=clean_yaml_media, timeout=image_timeout)
            self.set_data_media(metadata, data, 'art', is_primary, clean_if_loaded=clean_yaml_media, timeout=image_timeout)
            self.set_data_media(metadata, data, 'themes', is_primary, clean_if_loaded=clean_yaml_media, timeout=image_timeout)
            self.set_data_extras(metadata, data, 'extras', is_primary)

            index_list = [index for index in media.seasons]
            index_list = sorted(index_list)

            @parallelize
            def UpdateSeasons():
                for media_season_index in index_list:
                    Log('media_season_index is %s', media_season_index)
                    #Log('media_season_index is %s', type(media_season_index))
                    metadata_season = metadata.seasons[media_season_index]
                    if str(media_season_index) not in data['seasons']:
                        continue

                    @task
                    def UpdateSeason(metadata=metadata, data=data, media=media, metadata_season=metadata_season, media_season_index=media_season_index, is_primary=is_primary, clean_yaml_media=clean_yaml_media, image_timeout=image_timeout):
                        data_season = data['seasons'][str(media_season_index)]
                        self.set_data_media(metadata_season, data_season, 'posters', is_primary, clean_if_loaded=clean_yaml_media, timeout=image_timeout)
                        self.set_data_media(metadata_season, data_season, 'art', is_primary, clean_if_loaded=clean_yaml_media, timeout=image_timeout)
                        self.set_data_extras(metadata_season, data_season, 'extras', is_primary)


                        for media_episode_index in media.seasons[media_season_index].episodes:
                            metadata_episode = metadata.seasons[media_season_index].episodes[media_episode_index]

                            if 'episodes' not in data_season or str(media_episode_index) not in data_season['episodes']:
                                continue

                            data_episode = data_season['episodes'][str(media_episode_index)]
                            #Log(self.d(data_episode))

                            self.set_data(metadata_episode, data_episode, 'title', is_primary)
                            self.set_data(metadata_episode, data_episode, 'summary', is_primary)
                            self.set_data(metadata_episode, data_episode, 'originally_available_at', is_primary)

                            self.set_data_person(metadata_episode, data, 'writers', is_primary)
                            self.set_data_person(metadata_episode, data, 'directors', is_primary)
                            self.set_data_extras(metadata_episode, data_episode, 'extras', is_primary)
                            self.set_data_media(metadata_episode, data_episode, 'thumbs', is_primary, clean_if_loaded=clean_yaml_media, timeout=image_timeout)

            self.update_season_info(media, data, force=remote_updated)
        except Exception as e:
            Log.Exception('')



    def load_merged_data(self, filepath_list):
        if filepath_list is None or (filepath_list['show'] is None and len(filepath_list['seasons']) == 0):
            return None
        data = None
        for location in filepath_list['locations']:
            location_data = self.load_show_data(location)
            if data is None:
                if location_data is None:
                    # 기준 show.yaml을 읽을 수 없으면 기존 메타데이터 유지
                    Log.Error('YAML 로딩 실패: %s', location['show'])
                    return None
                data = location_data
            elif location_data is not None:
                self.fill_data(data, location_data)
        return data


    def get_primary_plan(self, media):
        try:
            filepath_list = self.get_yaml_filepath(media, 'show')
            if filepath_list is None or (filepath_list['show'] is None and len(filepath_list['seasons']) == 0):
                return {'filepath_list': filepath_list, 'data': None, 'is_primary': False}
            data = self.load_merged_data(filepath_list)
            if data is None:
                return {'filepath_list': filepath_list, 'data': None, 'is_primary': False, 'load_failed': True}
            if self.get(data, 'primary', 'false') != 'true':
                return {'filepath_list': filepath_list, 'data': data, 'is_primary': False}

            has_show_title = bool(self.get(data, 'title', None))
            has_show_summary = bool(self.get(data, 'summary', None))
            has_show_studio = bool(self.get(data, 'studio', None))
            has_show_genres = bool(self.get_list(data, 'genres'))
            has_show_roles = bool(self.get_person_list(data, 'roles'))
            has_show_posters = bool(self.get_media_list(data, 'posters'))
            has_show_art = bool(self.get_media_list(data, 'art'))
            has_show_themes = bool(self.get_media_list(data, 'themes'))

            need_show_info = not (
                has_show_title and has_show_summary and has_show_studio
                and has_show_genres and has_show_roles and has_show_posters
            )

            skip_episodes = set()
            skip_seasons = set()
            missing_episodes = 0
            seasons_data = data.get('seasons') or {}

            for media_season_index in media.seasons:
                s_key = str(media_season_index)
                data_season = seasons_data.get(s_key) or {}
                data_episodes = data_season.get('episodes') or {}
                media_episodes = media.seasons[media_season_index].episodes
                season_missing = 0
                for media_episode_index in media_episodes:
                    e_key = str(media_episode_index)
                    ep_data = data_episodes.get(e_key)
                    if ep_data and self.get(ep_data, 'title', None) and self.get_media_list(ep_data, 'thumbs'):
                        skip_episodes.add((s_key, e_key))
                    else:
                        season_missing += 1
                        missing_episodes += 1
                if season_missing == 0:
                    skip_seasons.add(s_key)

            need_remote = need_show_info or (missing_episodes > 0)
            yaml_skip = {
                'episodes': skip_episodes,
                'seasons': skip_seasons,
                'posters': has_show_posters,
                'art': has_show_art,
                'themes': has_show_themes,
                'skip_show_info': not need_show_info,
                'skip_all_seasons': (missing_episodes == 0),
            }
            Log(
                'YAML primary plan [%s]: need_remote=%s need_show_info=%s skip_eps=%s missing_eps=%s skip_seasons=%s/%s',
                media.id, need_remote, need_show_info, len(skip_episodes), missing_episodes, len(skip_seasons), len(media.seasons)
            )
            return {
                'filepath_list': filepath_list,
                'data': data,
                'is_primary': True,
                'need_remote': need_remote,
                'yaml_skip': yaml_skip,
            }
        except Exception as e:
            Log.Exception(str(e))
            return None


    def get_episode_files(self, media):
        # 에피소드별로 요청하면 오래 걸리고, 한번에 요청하면 JSON 최대 크기(5MB)를 넘을 수 있어서 나눠서 요청
        ret = {}
        try:
            start = 0
            while True:
                url = 'http://127.0.0.1:32400/library/metadata/%s/allLeaves?X-Plex-Container-Start=%s&X-Plex-Container-Size=500' % (media.id, start)
                container = self.my_JSON_ObjectFromURL(url)['MediaContainer']
                episodes = container.get('Metadata') or []
                for episode in episodes:
                    try:
                        ret[str(episode['ratingKey'])] = episode['Media'][0]['Part'][0]['file']
                    except Exception:
                        pass
                start += len(episodes)
                if not episodes or start >= int(container.get('totalSize') or 0):
                    break
        except Exception as e:
            Log.Exception(str(e))
        return ret


    # 한 폴더의 show.yaml, season.yaml
    def load_show_data(self, location):
        data = {}
        if location['show'] is not None:
            data = self.yaml_load(location['show'])
            if not isinstance(data, dict):
                return None
        data['seasons'] = self.index_to_dict(data.get('seasons'))

        for season_yamlpath in location['seasons']:
            try:
                tmp = self.yaml_load(season_yamlpath)
                if 'index' in tmp:
                    data['seasons'][str(tmp['index'])] = tmp
            except Exception as exception:
                Log.Exception(str(exception))

        for season in data['seasons'].values():
            season['episodes'] = self.index_to_dict(season.get('episodes'))
        return data


    def index_to_dict(self, value):
        ret = {}
        if isinstance(value, dict):
            for index, item in value.items():
                if isinstance(item, dict):
                    ret[str(index)] = item
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict) and 'index' in item and str(item['index']) not in ret:
                    ret[str(item['index'])] = item
        return ret


    # data에 없거나 비어 있는 값만 extra의 값으로 채움
    def fill_data(self, data, extra):
        for key, value in extra.items():
            if isinstance(data.get(key), dict) and isinstance(value, dict):
                self.fill_data(data[key], value)
            elif value and not data.get(key):
                data[key] = value


    # 시즌 제목·줄거리는 Plex에 직접 저장. DB가 바쁘면 오래 걸리므로 다른 값만 한 시즌씩 저장
    # force: 원격 모듈이 방금 시즌 정보를 저장한 경우 비교하지 않고 저장
    def update_season_info(self, media, data, force=False):
        try:
            wanted = []
            for media_season_index in sorted(media.seasons):
                data_season = data['seasons'].get(str(media_season_index))
                if data_season is None:
                    continue
                info = {}
                for field in ['title', 'summary']:
                    value = self.get(data_season, field, None)
                    if value is not None and value != 'null':
                        info[field] = value
                if info:
                    wanted.append((media_season_index, info))
            if not wanted:
                return

            container = JSON.ObjectFromURL('http://127.0.0.1:32400/library/metadata/%s/children' % media.id)['MediaContainer']
            section_id = container['librarySectionID']
            current = {}
            for season in container.get('Metadata') or []:
                current[str(season.get('ratingKey'))] = season

            started = time.time()
            for media_season_index, info in wanted:
                season = current.get(str(media.seasons[media_season_index].id))
                if season is not None and not force:
                    info = dict((field, value) for field, value in info.items() if (season.get(field) or '').strip() != value.strip())
                if not info:
                    continue
                if time.time() - started > 60:
                    Log.Error('시즌 정보 저장 지연, 나머지는 다음 새로고침에서 저장: %s', media_season_index)
                    break
                try:
                    self.set_season_info_by_web(media, media_season_index, section_id, info)
                except Exception as e:
                    Log.Error('시즌 정보 저장 실패: %s %s', media_season_index, str(e))
        except Exception as e:
            Log.Exception(str(e))


    def set_season_info_by_web(self, media, media_season_index, section_id, info):
        url = 'http://127.0.0.1:32400/library/sections/%s/all?type=3&id=%s&X-Plex-Token=%s' % (section_id, media.seasons[media_season_index].id, self.get_token())
        for field, value in info.items():
            url = '%s&%s.value=%s' % (url, field, String.Quote(value.encode('utf8')))
        urllib2.urlopen(PutRequest(url))
