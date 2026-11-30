import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 텃밭 가꾸기 소개 페이지",
  description: "텃밭에서 키우는 작물과 수확 일지를 소개하고, 작물 사진을 파일로 업로드할 수 있다. 방문자가 수확 일지에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
