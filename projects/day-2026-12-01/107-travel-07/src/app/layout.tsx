import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "열기구 여행 일지 사이트",
  description: "열기구 탑승 여행과 하늘 풍경을 공유하고, 열기구 사진을 파일로 업로드할 수 있다. 회원가입과 로그인으로 나만의 일지를 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
